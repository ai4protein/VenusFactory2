"""Independent recount of the public early openings only.

The numerical routine is the second implementation used for the previous
screen. It imports neither the eligibility implementation nor the ranking
code. This reader accepts only committed current-study files.
"""

from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys

HERE = Path(__file__).resolve().parent
REF = HERE.parent / "linkage-scale"
sys.path.insert(0, str(REF))
from scale_recount import (  # noqa: E402
    raw,
    sha,
    require,
    fit,
    reconstruct_scores,
    wave,
    U,
    STOP,
)
import scale_recount as math_check  # noqa: E402
from scale_ties import observation  # noqa: E402

PIN = "70406cbbb70186d5bc8e7c4765b873f8abdc62f1"
METHOD = "c6aa83c642cc7c9dcaba3adf4eee1e8c512062d9"
ROOT = "docs/rsi/journal-transfer/"
TARGETS = 137


def early_only(worktree):
    env = dict(
        os.environ,
        GIT_NO_LAZY_FETCH="1",
        GIT_ALLOW_PROTOCOL="",
        GIT_OPTIONAL_LOCKS="0",
        GIT_NO_REPLACE_OBJECTS="1",
    )

    def git(*args):
        return subprocess.check_output(["git", "-C", str(worktree), *args], env=env)

    git("merge-base", "--is-ancestor", METHOD, PIN)
    files = {}

    def blob(name):
        require(
            name
            in (
                "early.json",
                "capacity.json",
                "design_00.jsonl",
                "design_01.jsonl",
                "design_02.jsonl",
                "design_03.jsonl",
                "design_04.jsonl",
            ),
            "unexpected source",
        )
        data = git("cat-file", "blob", PIN + ":" + ROOT + name)
        files[name] = sha(data)
        return data

    answers = json.loads(blob("early.json"))
    recorded = json.loads(blob("capacity.json"))
    require(
        answers["phase"] == "early" and files["early.json"] == recorded["disclosed"], "early digest"
    )
    expect = [
        (j, s, k)
        for j in range(STOP)
        for s in range(2)
        for k in range(8 + s)
        if not (s == 1 and k == 4)
    ]
    require(len(expect) == len(answers["rows"]) == 6464, "opening count")
    openings = {}
    secrets_seen = set()
    for loc, fields in zip(expect, answers["rows"], strict=True):
        require(len(fields) == 5 and tuple(fields[:3]) == loc, "early address")
        column, salt = fields[3:]
        require(
            type(column) is int
            and 0 <= column < 12
            and len(salt) == 64
            and salt not in secrets_seen,
            "opened column",
        )
        secrets_seen.add(salt)
        tag = sha(raw(["linkage-scale", answers["plan"], *fields]))
        openings[loc] = column, tag
    lines = []
    for name in (
        "design_00.jsonl",
        "design_01.jsonl",
        "design_02.jsonl",
        "design_03.jsonl",
        "design_04.jsonl",
    ):
        batch = blob(name).splitlines(keepends=True)
        require(len(batch) == 80, "full early shard length")
        lines.extend(batch)
    mixed = ROOT + "design_05.jsonl"
    path = worktree / mixed
    require(path.resolve() == path.absolute() and not path.is_symlink(), "mixed path")
    obj = git("rev-parse", "--verify", PIN + ":" + mixed).strip()
    require(git("ls-files", "--stage", "--", mixed).split()[1] == obj, "mixed shard index")
    require(path.stat().st_size == int(git("cat-file", "-s", obj.decode())), "mixed shard size")
    with path.open("rb", buffering=0) as stream:
        for j in range(400, STOP):
            line = bytearray()
            while True:
                octet = stream.read(1)
                require(octet and len(line) < 75000, "missing early newline")
                line += octet
                if octet == b"\n":
                    break
            require(json.loads(line)["j"] == j, "mixed shard prefix")
            lines.append(bytes(line))
        require(stream.tell() == sum(map(len, lines[400:])), "prefix boundary")
    files["design_05.jsonl_first_four_lines_only"] = sha(b"".join(lines[400:]))
    material = []
    for j, line in enumerate(lines):
        rec = json.loads(line)
        require(j < STOP and rec["j"] == j and raw(rec) == line, "early component")
        examples = []
        for s in range(2):
            group = []
            for k in range(8 + s):
                if s == 1 and k == 4:
                    continue
                c, h = openings[j, s, k]
                require(rec["commitments"][s][k] == h, "early commitment")
                matrix = rec["matrices"][s][k]
                require(len(matrix) == 12 and all(len(r) == 12 for r in matrix), "feature shape")
                require(
                    all(type(v) is int and 0 <= v <= U for r in matrix for v in r), "feature range"
                )
                group.append((matrix, c))
            require(len(set(c for _, c in group)) == 8, "candidate reuse")
            examples.extend(group)
        material.append(examples)
    require(len(material) == STOP, "component count")
    return material, recorded, files


def summarize(waves, key):
    rows = [w[key] for w in waves]
    count, journals, seen = Counter(), Counter(), Counter()
    paired = []
    for info in rows:
        count.update(info["count"])
        journals.update(info["journal"])
        seen.update(k for k, v in info["journal"].items() if v)
        paired.extend(info["paired"])
    failure = []
    for action in range(3):
        for kind in ("error", "best"):
            name = f"{kind}_{action}"
            if journals[name] < 8:
                failure.append(
                    dict(condition=name, unit="component", minimum=8, count=journals[name])
                )
            if seen[name] < 3:
                failure.append(dict(condition=name, unit="wave", minimum=3, count=seen[name]))
    for name in ("optimum_changes", "switch"):
        if journals[name] < 16:
            failure.append(dict(condition=name, unit="component", minimum=16, count=journals[name]))
    require(len(paired) == 320 and count["decisions"] == 7680, "assessment volume")
    sd = statistics.stdev(paired)
    return dict(
        available=not failure,
        decisions=dict(count),
        journals=dict(journals),
        waves=dict(seen),
        paired_n=len(paired),
        sum_delta=sum(paired),
        sum_squared=sum(x * x for x in paired),
        sd_x1000=round(1000 * sd),
        scale_x1000=round(2800 * sd / TARGETS**0.5),
        divisor=96 if key == "decision" else 2304,
    ), failure


def check_early(repo):
    examples, recorded, hashes = early_only(repo)
    weights = fit(examples)
    require(weights == recorded["coefficients"], "fitting coefficients")
    table = reconstruct_scores(examples, weights)
    require(sha(raw(table)) == recorded["origin"], "complete early ranking digest")
    waves = []
    diagnostics = []
    for i in range(4):
        observed, diag = wave(table, i)
        if observed != recorded["raw"][i]:
            for key in ("decision", "approval"):
                for field in ("count", "journal", "paired"):
                    if observed[key][field] != recorded["raw"][i][key][field]:
                        raise ValueError(f"Wave {i + 1} {key} {field} mismatch")
            raise ValueError("early wave shape")
        waves.append(observed)
        diagnostics.append(diag)
    results = {}
    reasons = {}
    for level in ("decision", "approval"):
        result, failures = summarize(waves, level)
        require(result == recorded["screen"][level], "pooled statistics " + level)
        results[level] = result
        reasons[level] = failures
    ok = all(s["available"] for s in results.values())
    require(recorded["qualified"] is ok and recorded["target_n"] == TARGETS, "eligibility")
    for w in waves:
        for level in ("decision", "approval"):
            del w[level]["paired"]
    totals = {}
    for level in ("decision", "approval"):
        totals[level] = {}
        for unit in ("count", "journals"):
            totals[level][unit] = dict(
                sum((Counter(d[level][unit]) for d in diagnostics), Counter())
            )
    return dict(
        snapshot=PIN,
        protocol=METHOD,
        public_input_sha256=hashes,
        evidence="Public early components 0 through 403 only. No later values loaded.",
        early_openings_verified=6464,
        origin_sha256=sha(raw(table)),
        fitted_coefficients_match=True,
        all_per_wave_counts_and_paired_differences_match=True,
        pooled_statistics_match=True,
        capacity_pass=ok,
        failed_requirements=reasons,
        by_wave=waves,
        screen=results,
        descriptive_only_by_wave=diagnostics,
        descriptive_only_aggregate=totals,
    )


def ties(previous):
    here = Path(__file__).resolve().parent
    audit = vars(math_check) | {"early_only": early_only}
    check = audit["require"]

    rows, report, hashes = audit["early_only"](here.parents[2])
    check(previous["public_input_sha256"] == hashes, "changed public inputs")
    model = audit["fit"](rows)
    check(model == report["coefficients"], "fit")
    table = audit["reconstruct_scores"](rows, model)
    check(audit["sha"](audit["raw"](table)) == report["origin"], "early rank table")
    waves = [observation(audit, table, w) for w in range(4)]
    summary = {}
    for dim in ("slots", "components"):
        result = Counter()
        for item in waves:
            result.update(item[dim])
        summary[dim] = dict(result)
    c = summary["slots"]
    official = previous["screen"]["approval"]["decisions"]
    check(c["eligible"] == official["restore_eligible"], "eligible")
    check(c["return_chosen"] == official.get("choice_2", 0), "return count")
    check(
        c["tied"]
        == sum(
            c[k]
            for k in (
                "all_eight_method_values_equal",
                "varied_method_values_but_equal_stratum_sums",
                "different_stratum_sums_same_total",
                "tie_only_after_stratum_or_gain_rounding",
            )
            if k in c
        ),
        "tie partition",
    )
    check(
        sum(v for k, v in c.items() if k not in ("eligible", "tied")) == c["eligible"], "partition"
    )
    return dict(
        scope="Descriptive decomposition of second-anchor approval decisions only",
        units="Published per-query millionths before averaging over six choices per stratum",
        early_rank_digest=report["origin"],
        by_wave=waves,
        overall=summary,
    )


def run(save):
    plan = json.loads((HERE / "design.lock").read_bytes())
    for name in ("scale_recount.py", "scale_ties.py"):
        src = REF / name
        require(
            sha256(src.read_bytes()).hexdigest()
            == plan["files"][src.relative_to(HERE.parents[2]).as_posix()],
            "reference changed",
        )
    outcome = check_early(HERE.parents[2])
    extra = ties(outcome)
    for name, x in [("recount.json", outcome), ("ties.json", extra)]:
        path = HERE / name
        data = raw(x)
        require(path.resolve() == path.absolute() and not path.is_symlink(), "path")
        if save:
            with path.open("xb") as fp:
                fp.write(data)
        require(path.read_bytes() == data, "reproduction failed")
        print(name, sha(data))
    print("eligible", outcome["capacity_pass"], "failed", outcome["failed_requirements"])
    print(extra["overall"]["slots"])


if __name__ == "__main__":
    require(sys.argv[1:] in (["--record"], ["--check"]), "mode")
    run(sys.argv[1] == "--record")
