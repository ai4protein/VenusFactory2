"""Prepare the dated replication in a new directory, or check an existing copy."""
import argparse
import ast
import hashlib
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PREVIOUS = HERE.parent/"revision-alerts"
STUDY = HERE.relative_to(ROOT)

# The probability model, decision rules, reporting conditions, numerical
# thresholds and random numbers are unchanged. Only these references move.
CALENDAR = {
    "HYPOTHESES.md": [("July 2022 to December 2024", "January 2024 to June 2026", 1)],
    "WRITING.md": [("four molecular biology waves", "four bioinformatics waves", 1)],
    "alert_inputs.py": [
        ("date(2022, 7, 1) <= month <= date(2024, 12, 1)",
         "date(2024, 1, 1) <= month <= date(2026, 6, 1)", 1),
        ("12*(month.year-2022)+month.month-7", "12*(month.year-2024)+month.month-1", 1),
    ],
    "alert_evaluate.py": [
        ("12*(when.year-2022)+when.month-7", "12*(when.year-2024)+when.month-1", 1),
    ],
    "alert_aggregate.py": [
        ("{2022+(t+6)//12:04}-{(t+6)%12+1:02}", "{2024+t//12:04}-{t%12+1:02}", 1),
    ],
    "test_delivery.py": [("VF2_ALERT_CACHE", "VF2_TRANSFER_CACHE", 1)],
    "test_alert_aggregate.py": [("2024-12", "2026-06", 1)],
    "test_alert_evaluate.py": [
        ("2022-07", "2024-01", 3), ("2024-12-31", "2026-06-30", 2),
        ("2025-06-29", "2026-12-27", 1), ("2025-06-30", "2026-12-28", 1),
    ],
    "observations/test_prefix.py": [("2022-07", "2024-01", 1), ("2022-08", "2024-02", 1)],
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def need(ok, message):
    if not ok:
        raise ValueError(message)


def checked(path, pin=None):
    need(path.is_file() and path.resolve() == path, "Unavailable or redirected input")
    data = path.read_bytes().replace(b"\r\n", b"\n")
    need(pin is None or digest(data) == pin, "Different source file "+path.name)
    return data


def calendar_copy(name, data):
    if name not in CALENDAR:
        return data
    text = data.decode("utf8")
    for old, new, n in CALENDAR[name]:
        need(text.count(old) == n, "Unexpected calendar in "+name)
        text = text.replace(old, new)
    if name.endswith(".py"):
        ast.parse(text)
    return text.encode("utf8")


def inputs():
    """Use only named public sources and tests. No response or forecast archives."""
    config = json.loads(checked(HERE/"inherited.json"))
    need(set(CALENDAR) <= set(config["revision_alerts"]), "Unapplied calendar changes")
    files = {}

    def add(relative, data):
        key = Path(relative)
        need(not key.is_absolute() and ".." not in key.parts and key not in files, "Duplicate or unsafe name")
        files[key] = data

    for name, pin in config["shared"].items():
        need(re.fullmatch(r"[\w./-]+", name) and ".." not in name and not name.startswith("/"), "File path")
        add(name, checked(ROOT/name, pin))
    support = ROOT/"docs/rsi/assessment-changes/check_examples.py"
    need(support.relative_to(ROOT) in files and support.with_name("example_inputs.json").relative_to(ROOT) in files,
         "Missing dependencies")
    spec = spec_from_file_location("assessment_source_list", support)
    helper = module_from_spec(spec)
    spec.loader.exec_module(helper)
    for source, relative in helper.sources().items():
        if relative in files:
            need(files[relative] == checked(source), "Conflicting source")
        else:
            add(relative, checked(source))
    for name, pin in config["revision_alerts"].items():
        need(re.fullmatch(r"(?:observations/)?[\w-]+\.(py|md|json)", name), "Inherited path")
        if name.endswith(".json"):
            need(name in {"first_frame.json", "first_collection.json", "stop.json"}, "Non-method file")
        dest = "prior_stop.json" if name == "stop.json" else name
        add(STUDY/dest, calendar_copy(name, checked(PREVIOUS/name, pin)))
    for name in config["local"]:
        need(re.fullmatch(r"[\w-]+\.(py|md|json)", name), "Local path")
        if name.endswith(".json"):
            need(name in {"inherited.json", "history.json"}, "Unexpected data source")
        add(STUDY/name, checked(HERE/name))
    return files


def stage(root, verify=False):
    need(root.is_absolute() and root.resolve() == root and root.is_dir(), "Use an absolute directory")
    need(not root.is_relative_to(ROOT) and not ROOT.is_relative_to(root), "Use a separate directory")
    need(verify or not any(root.iterdir()), "Use an empty directory")
    files = inputs()
    for relative, data in sorted(files.items()):
        dest = root/relative
        if not verify:
            dest.parent.mkdir(exist_ok=True, parents=True)
            need(dest.resolve() == dest, "Redirected output")
            with dest.open("xb") as handle:
                need(handle.write(data) == len(data), "Short write")
        need(dest.is_file() and dest.resolve() == dest and dest.read_bytes() == data, "Changed file "+relative.name)
    # Also reject a shadow module that could displace a checked dependency.
    found = {p.relative_to(root) for p in root.rglob("*.py")}
    need(found == {n for n in files if n.suffix == ".py"}, "Unexpected module")
    manifest = {k.as_posix(): digest(v) for k, v in files.items()}
    return manifest


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path)
    cli.add_argument("--verify", action="store_true")
    args = cli.parse_args()
    plan = stage(args.directory, args.verify)
    result = json.dumps(plan, sort_keys=True, separators=(",", ":")).encode("ascii")
    print("Method files", len(plan), digest(result))


if __name__ == "__main__":
    main()
