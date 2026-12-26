"""Guarded collection, replay and holdout access for the frozen screening trial.

The collection code and its original hashes remain unchanged. A seal verifies
the recorded files against local digests. It cannot authenticate an archive
whose manifest and data have both been replaced.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import screen_trials as trials

check = trials.runner.check
digest = trials.corpus.digest


def _read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=trials.sc.unique)


def _inventory(base, *, full):
    """Reject unfinished, ambiguous, altered or extraneous attempts before dispatch."""
    dispatch = base / "dispatch.json"
    folder = base / "calls"
    blueprint = trials.plan(base)
    names = set(blueprint["order"])
    check(len(names) == len(blueprint["order"]) == 60, "Unexpected trial allocation")
    check(not folder.is_symlink(), "Unexpected receipt directory")
    files = list(folder.iterdir()) if folder.exists() else []
    check(all(p.is_file() and not p.is_symlink() and p.suffix == ".json" and p.stem in names
              for p in files), "Pending or unexpected attempt")
    found = {p.stem for p in files}
    if full:
        check(found == names, "Incomplete trial records")
    if dispatch.exists():
        check(_read(dispatch) == blueprint, "Protocol changed")
    else:
        check(not found and not full, "Missing dispatch")
    reviews = _read(base / "corpus.json")["reviews"]
    families = {}
    for key, info in reviews.items():
        if info["status"] != "use":
            continue
        check(key and Path(key).name == key and "/" not in key and "\\" not in key, "Invalid review name")
        group = info["group"]
        check(families.setdefault(info["family"], group) == group, "Family shared across blocks")
    expected = {f"g{g}-{phase}" for g in range(1, 5) for phase in ("gate", "audit", "feedback")}
    check(set(families.values()) == expected | {"test"}, "Unexpected review allocation")
    if full:
        return dict(dispatch=digest(dispatch), calls={n: digest(folder / (n + ".json")) for n in sorted(names)})
    return found


def _replay_existing(base, found):
    """Check all existing prompts and responses before allowing a new request."""
    blocks = trials.load(base)
    histories = {(c, a): [] for c in trials.CHAINS for a in trials.sc.ARMS}
    incomplete = False
    for gen in range(1, 5):
        wave = list(trials.jobs(gen))
        recorded = [job for job in wave if job[2] in found]
        check(not (incomplete and recorded), "Missing earlier generation")
        incomplete = len(recorded) != len(wave)
        successes = 0
        for c, arm, name in recorded:
            history = [] if gen == 1 else histories[c, arm]
            question = trials.prompt(history, arm, c)
            _, proposal, error = trials.attempt(base / "calls", name, question, None)
            successes += proposal is not None
            for target in (trials.sc.ARMS if gen == 1 else (arm,)):
                h = histories[c, target]
                trial = trials.sc.advance(blocks, gen, *trials.current(h), proposal, error, target)
                h.append(dict(trial, slot=name))
        if not incomplete and not successes:
            raise RuntimeError("Entire generation failed. All attempts retained.")


def _verify(base):
    path = base / "locked.json"
    check(path.is_file() and not path.is_symlink(), "No trial seal")
    expected = _inventory(base, full=True)
    check(_read(path) == expected, "Trial records changed")
    return expected


def seal(base):
    """Validate an existing seal, or finish sealing 60 complete receipts offline."""
    base = Path(base)
    path = base / "locked.json"
    if not path.exists():
        manifest = _inventory(base, full=True)
        _replay_existing(base, set(manifest["calls"]))
        check(_inventory(base, full=True) == manifest, "Trial changed during replay")
        trials.runner.save(path, manifest)
    return _verify(base)


def read_test(base):
    """Require a pre-existing seal. This function cannot create one or make requests."""
    base = Path(base)
    _verify(base)
    return trials.load(base, test=True)


def resume(base, complete=None, workers=1):
    """Continue only an unsealed collection. A sealed study always replays offline."""
    base = Path(base)
    check(type(workers) is int and 1 <= workers <= 18, "Invalid worker count")
    marker = base / ".screen-resume"
    check(not marker.exists(), "Unfinished or concurrent collection")
    if (base / "locked.json").exists() or complete is None:
        _verify(base)
        return trials.run(base, workers=workers)
    check(callable(complete), "Invalid completion function")
    with marker.open("x", encoding="utf8"):
        pass
    try:
        check(not (base / "locked.json").exists(), "Trial already sealed")
        found = _inventory(base, full=False)
        _replay_existing(base, found)
        result = trials.run(base, complete=complete, workers=workers)
        _verify(base)
        return result
    finally:
        marker.unlink()
