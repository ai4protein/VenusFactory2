"""Track offline regression suites across Agent, Scientist and Researcher revisions.

Run from the repository root. A run can propose an extended test catalogue but
cannot edit a reviewed version. Comparison reads saved observations only.
"""

import argparse
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

SCHEMA = "venus.offline-checks.v1"
MODES = ("agent", "scientist", "researcher", "shared")
STATES = ("passed", "failed", "skipped", "error", "missing")
# Keep selection in reviewed source. Never execute paths supplied in reports.
CORE = {
    "tests/mcp/test_discovery_budget.py": "agent",
    "tests/harness/test_scientist_runtime_matrix.py": "scientist",
    "tests/researcher/test_research_dossier.py": "researcher",
    "tests/harness/providers/test_web_mode_routing.py": "shared",
}
REGISTRY = Path("configs/rsi/framework_history")
# The reviewed catalogues hash the full pytest parameter suffix. Starting
# with pytest 9.2, long strings otherwise become positional IDs such as key0.
PARAMETER_ID_OPTIONS = ("-o", "parametrize_long_str_id_strategy=legacy")


def digest(data):
    raw = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def unique(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def read(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def save(path, content):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(content, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


def catalog(parent, checks):
    return {
        "schema": SCHEMA,
        "version": parent["version"] + 1 if parent else 1,
        "parent": digest(parent) if parent else None,
        "checks": checks,
    }


def validate_checks(checks):
    if not isinstance(checks, dict) or not checks:
        raise ValueError("empty catalogue")
    for key, fingerprint in checks.items():
        mode, sep, name = key.partition("/")
        if (
            mode not in MODES
            or not sep
            or not re.fullmatch(r"[\w./:-]+", name)
            or not isinstance(fingerprint, str)
            or not re.fullmatch("[0-9a-f]{64}", fingerprint)
        ):
            raise ValueError("invalid check ID or fingerprint")


def load_history(folder):
    parent = None
    for path in sorted(folder.glob("v*.json")):
        entry = read(path)
        checks = entry["checks"]
        validate_checks(checks)
        expected = catalog(parent, checks)
        if digest(entry) != digest(expected) or path.name != f"v{expected['version']:04d}.json":
            raise ValueError("broken catalogue lineage")
        if parent and (checks == parent["checks"] or parent["checks"].keys() - checks.keys()):
            raise ValueError("empty upgrade or removed check")
        if {key.split("/")[0] for key in checks} != set(MODES):
            raise ValueError("incomplete mode coverage")
        parent = entry
    return parent


def changes(old, new):
    return {
        "added": sorted(new.keys() - old.keys()),
        "removed": sorted(old.keys() - new.keys()),
        "revised": sorted(k for k in old.keys() & new.keys() if old[k] != new[k]),
    }


def identity(node):
    # Pytest parameter values may be long or private. Keep only a hash of the suffix.
    name, bracket, params = node.partition("[")
    return name + ("--" + digest(params)[:20] if bracket else "")


def source_fingerprint(path):
    # Treat a changed fixture or module as a change to the test, conservatively.
    files = [path, *(parent / "conftest.py" for parent in path.parents if (parent / "conftest.py").is_file())]
    if path.match("tests/framework/*/test_*_review.py"):
        files.append(Path("tests/framework/review_probe.py"))
        files.append(Path("frontend/scripts/review-audit.mjs"))
    return digest({p.as_posix(): p.read_text(encoding="utf-8") for p in files})


class Observation:
    """pytest plugin. Unexecuted items stay in the denominator, including after an interrupt."""

    def __init__(self, files):
        self.files = files
        self.checks = {}
        self.results = {}
        self.seen = set()
        self.errors = []

    def pytest_collection_finish(self, session):
        prints = {}
        for item in session.items:
            module = item.nodeid.split("::", 1)[0]
            if module not in self.files:
                raise ValueError("unexpected test module")
            if module not in prints:
                prints[module] = source_fingerprint(Path(module))
            key = self.files[module] + "/" + identity(item.nodeid)
            if key in self.checks:
                self.errors.append("duplicate case")
            self.checks[key] = prints[module]
            self.results[key] = "missing"
        if self.files.keys() - prints.keys():
            self.errors.append("uncollected test module")

    def pytest_runtest_logreport(self, report):
        module = report.nodeid.split("::", 1)[0]
        key = self.files.get(module, "") + "/" + identity(report.nodeid)
        phase = (key, report.when)
        if key not in self.results or phase in self.seen:
            self.errors.append("unexpected or retried case")
            return
        self.seen.add(phase)
        if report.failed:
            self.results[key] = "failed" if report.when == "call" else "error"
        elif report.skipped or hasattr(report, "wasxfail"):
            if self.results[key] not in ("failed", "error"):
                self.results[key] = "skipped"
        elif report.when == "call" and report.passed and self.results[key] == "missing":
            self.results[key] = "passed"


def summarize(results):
    rows = {}
    for mode in MODES:
        counts = Counter(value for key, value in results.items() if key.startswith(mode + "/"))
        rows[mode] = {**{v: counts[v] for v in STATES}, "total": counts.total()}
    return rows


def evaluate(parent, observation, exit_code):
    old = parent["checks"] if parent else {}
    delta = changes(old, observation.checks)
    expected = dict.fromkeys(old, "missing") | observation.results
    errors = list(observation.errors)
    if observation.checks:
        validate_checks(observation.checks)
    if exit_code not in (0, 1):
        errors.append(f"pytest exit {exit_code}")
    if not expected or any(row["total"] == 0 for row in summarize(expected).values()):
        errors.append("incomplete mode coverage")
    ok = exit_code == 0 and not errors and set(expected.values()) == {"passed"}
    state = "blocked" if not ok else "review" if any(delta.values()) else "passed"
    proposal = catalog(parent, observation.checks) if state == "review" else None
    return {
        "status": state,
        "catalog_version": parent["version"] if parent else 0,
        "catalog_digest": digest(parent),
        "delta": delta,
        "checks": old | observation.checks,
        "results": expected,
        "errors": errors,
        "pytest_exit": exit_code,
    }, proposal


def verify(report):
    if report["schema"] != SCHEMA or report["digest"] != digest({k: v for k, v in report.items() if k != "digest"}):
        raise ValueError("invalid or modified run")
    validate_checks(report["checks"])
    if report["checks"].keys() != report["results"].keys() or set(report["results"].values()) - set(STATES):
        raise ValueError("unknown or missing outcome")
    if report["errors"] or report["pytest_exit"] not in (0, 1):
        raise ValueError("incomplete or retried run")
    return report


def compare(left, right):
    a, b = verify(left), verify(right)
    old, new = a["results"], b["results"]
    delta = changes(a["checks"], b["checks"])
    common = (old.keys() & new.keys()) - set(delta["revised"])
    transitions = Counter((old[k], new[k]) for k in common)
    unobserved = sorted(k for k in common if "missing" in (old[k], new[k]))
    changed = sorted(
        k
        for k in a["environment"].keys() | b["environment"].keys()
        if a["environment"].get(k) != b["environment"].get(k)
    )
    reasons = []
    if changed:
        reasons.append("environment_changed")
    if (a["catalog_version"], a["catalog_digest"]) != (b["catalog_version"], b["catalog_digest"]):
        reasons.append("different_catalogues")
    if any(r["status"] == "review" or r["catalog_version"] < 1 or any(r["delta"].values()) for r in (a, b)):
        reasons.append("unreviewed_checks")
    if any(delta.values()):
        reasons.append("different_checks")
    if unobserved:
        reasons.append("missing_checks")
    comparable = not reasons
    return {
        "scope": SCHEMA,
        "before": a["revision"],
        "after": b["revision"],
        "run_digests": [a["digest"], b["digest"]],
        "same_panel_and_environment": comparable,
        "comparison_limits": reasons,
        "catalogues": [{"version": r["catalog_version"], "digest": r["catalog_digest"]} for r in (a, b)],
        "environment_changes": changed,
        "before_counts": summarize(old),
        "after_counts": summarize(new),
        "panel_changes": delta,
        "unobserved": unobserved,
        "matching_checks": len(common),
        "transitions": {f"{x}_to_{y}": v for (x, y), v in sorted(transitions.items())},
        "fixed": sorted(k for k in common if old[k] == "failed" and new[k] == "passed") if comparable else [],
        "regressions": sorted(k for k in common if old[k] == "passed" and new[k] != "passed"),
    }


def markdown(report):
    lines = [
        f"## Offline framework checks — {report['status']}",
        "",
        "Software checks only. No live provider or scientific performance is assessed.",
        "",
        f"Reviewed catalogue v{report['catalog_version']} · revision {report['revision']}",
        "",
        "| Mode | Passed | Failed | Skipped | Error | Missing | Total |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for mode, row in summarize(report["results"]).items():
        lines.append("| " + mode + " | " + " | ".join(str(n) for n in row.values()) + " |")
    lines.extend(["", " · ".join(f"{len(v)} {k}" for k, v in report["delta"].items())])
    for key, state in sorted(report["results"].items()):
        if state != "passed":
            lines.append(f"\n- {state} — `{key}`")
    lines.extend(f"\n- {error}" for error in report["errors"])
    return "\n".join(lines) + "\n"


def run(out, revision):
    import pytest

    parent = load_history(REGISTRY)
    files = dict(CORE)
    for mode in MODES:
        for path in sorted(Path("tests/framework", mode).glob("test_*.py")):
            files[path.as_posix()] = mode
    observation = Observation(files)
    env = {
        "python": f"{sys.version_info.major}.{sys.version_info.minor}",
        "node": subprocess.check_output(["node", "-v"], text=True, timeout=10).strip(),
        "pytest": pytest.__version__,
        "platform": platform.system(),
        "free_catalogue": digest(read(Path("configs/harness/free_execution_catalog.json"))),
        "harness_pins": read(Path("configs/harness/versions.json")),
        "collector": digest(Path(__file__).read_text(encoding="utf-8")),
    }
    origin = "archive-declared" if revision else "checkout"
    if not revision:
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        if subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=normal"]):
            revision += "-dirty"
    if not re.fullmatch("[0-9a-f]{40}(-dirty)?", revision):
        raise ValueError("expected a full source revision")
    out.mkdir(parents=True, exist_ok=False)
    os.environ.update(
        PYTHON_DOTENV_DISABLED="1",
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        VENUS_WORKER_AUTOSTART="0",
        PYTEST_ADDOPTS="",
    )
    args = ["-p", "no:terminal", "-p", "no:cacheprovider", *PARAMETER_ID_OPTIONS, *files]
    status = int(pytest.main(args, plugins=[observation]))
    result, proposal = evaluate(parent, observation, status)
    report = dict(result, schema=SCHEMA, revision=revision, revision_source=origin, environment=env)
    report["digest"] = digest(report)
    save(out / "run.json", report)
    if proposal:
        save(out / "candidate.json", proposal)
    summary = markdown(report)
    (out / "summary.md").write_text(summary, encoding="utf-8")
    print(summary)
    return 0 if report["status"] == "passed" else 2 if proposal else 1


def review_extension(parent, report, proposal, head):
    """Only additive navigation regressions from this clean checkout are eligible."""
    verify(report)
    delta = changes(parent["checks"], report["checks"])
    for key in delta["added"]:
        mode, name = key.split("/", 1)
        prefix = f"tests/framework/{mode}/test_{mode}_review.py::test_"
        if mode not in {"agent", "scientist", "researcher"} or not name.startswith(prefix):
            raise ValueError("unexpected test outside mode navigation")
    if (
        not re.fullmatch("[0-9a-f]{40}", head)
        or report.get("revision_source") != "checkout"
        or report["revision"] != head
        or report["status"] != "review"
        or report["pytest_exit"] != 0
        or set(report["results"].values()) != {"passed"}
        or report["catalog_digest"] != digest(parent)
        or report["catalog_version"] != parent["version"]
        or report["delta"] != delta
        or not delta["added"]
        or delta["removed"]
        or delta["revised"]
        or digest(proposal) != digest(catalog(parent, report["checks"]))
    ):
        raise ValueError("review extension requires passing, additive checks from the current checkout")
    return proposal


def stage_reviews(out):
    """Rebuild the candidate from source. Leave the new file uncommitted for review."""
    status = run(out, None)
    if status != 2:
        return status
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    if subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=normal"]):
        raise ValueError("use a clean checkout and an output folder outside tracked source")
    entry = review_extension(load_history(REGISTRY), read(out / "run.json"), read(out / "candidate.json"), head)
    target = REGISTRY / f"v{entry['version']:04d}.json"
    save(target, entry)
    print(f"Review {target} and rerun the framework checks before committing.")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    stage = commands.add_parser("stage-reviews", help="Run and stage only new, passing UI review checks")
    stage.add_argument("out", type=Path, help="Fresh evidence directory outside the source tree")
    collect = commands.add_parser("run")
    collect.add_argument("out", type=Path, help="New directory, never overwrite an earlier run")
    collect.add_argument("--archive-revision", help="Declared Git SHA for an exported source tree")
    diff = commands.add_parser("compare")
    diff.add_argument("before", type=Path)
    diff.add_argument("after", type=Path)
    args = parser.parse_args()
    if args.action == "stage-reviews":
        return stage_reviews(args.out)
    if args.action == "run":
        return run(args.out, args.archive_revision)
    print(json.dumps(compare(read(args.before), read(args.after)), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
