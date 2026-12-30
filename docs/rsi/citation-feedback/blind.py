"""The first, outcome-free manifest. Only a named, verified manifest can open the training subset."""

import sys

import check_series
import feasibility
import masked
import open_keys
import series
from transport import HERE, digest, need, pack, write

ROOT = HERE.parents[2]
SRC = ROOT / "src" / "agent" / "scientist" / "evidence_lab"
LOCK = HERE / "blind.lock"
FIXED = (
    "ALLOCATION.md",
    "OUTCOMES.md",
    "GOVERNANCE.md",
    "MEMORY.md",
    "CAPACITY.md",
    "check_series.py",
    "masked.py",
    "project_mask.py",
    "open_keys.py",
    "trial.py",
    "retrieval.py",
    "controls.py",
    "succession.py",
    "valuation.py",
    "feasibility.py",
    "blind.py",
    "test_masked.py",
    "test_trial.py",
    "test_valuation.py",
    "test_succession.py",
    "format.jsonl",
    "cloud.jsonl",
    "check_frame.py",
    "FORMAT.md",
    "COLLECTION.md",
)


def signature(paths):
    pins = {}
    for p in paths:
        need(p.is_file() and not p.is_symlink() and p.resolve() == p.absolute())
        name = p.relative_to(ROOT).as_posix()
        need(name not in pins)
        pins[name] = digest(p.read_bytes())
    return pins


def stamp():
    plan = masked.plan()
    preflight = {HERE / f for f in series.CODE + FIXED}
    files = preflight | {series.LOCK, *series.LOGS, *series.OUTPUTS, masked.PLAN}
    for hashes in plan["shards"].values():
        files.update(HERE / f for f in hashes)
    files.update(SRC / f for f in ("paired_memory.py", "return_policy.py", "offline_replay.py"))
    files.add(ROOT / "tests" / "rsi" / "test_paired_memory.py")
    need(not (SRC.parent.parent / "__init__.py").exists())
    files.update(p / "__init__.py" for p in (SRC, SRC.parent))
    return signature(sorted(files))


def pin():
    payload = pack(stamp())
    need(LOCK.read_bytes() == payload and not LOCK.is_symlink())
    return digest(payload)


def outcome_free():
    check_series.audit()
    for p in (0, 1):
        masked.inputs(p)


def retain(file, data):
    need(not file.is_symlink())
    if not file.exists():
        write(file, data)
    need(file.read_bytes() == pack(data))


def freeze():
    need(not any(p.exists() for p in (LOCK, *open_keys.OUTPUT, feasibility.SCREEN)))
    outcome_free()
    write(LOCK, stamp())
    print("manifest", pin())


def train(key):
    need(key == pin())
    need(not any(p.exists() for p in open_keys.OUTPUT[1:]))
    outcome_free()
    release = open_keys.local(0)
    need(key == pin())
    retain(open_keys.OUTPUT[0], release)
    result = feasibility.assess()
    need(key == pin())
    retain(feasibility.SCREEN, result)
    print("screen", result["qualified"], "journals reserved", result["target_n"])
    for k, v in result["screen"].items():
        print(
            k,
            "available",
            v["available"],
            "n",
            v["paired_n"],
            "spread",
            v["sd_x1000"] / (1000 * v["divisor"] * 1000000),
            "sensitivity",
            v["scale_x1000"] / (1000 * v["divisor"] * 1000000),
        )
        print("journal counts", v["journals"])


if __name__ == "__main__":
    opt = sys.argv[1:]
    if opt == ["--freeze"]:
        freeze()
    elif len(opt) == 2 and opt[0] == "--training":
        train(opt[1])
    elif opt == ["--check"]:
        print("verified", pin())
        outcome_free()
        print("development", feasibility.checked()["qualified"])
    else:
        raise ValueError("Expected freeze, training with manifest digest, or check")
