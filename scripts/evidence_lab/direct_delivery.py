"""Synchronized delivery sensitivity for frozen streams of absolute proposals.

No proposal generation, outcome imputation or external fitting occurs here.
The original donor offers always define the external supervisory challenge.
"""
from __future__ import annotations

from collections import Counter
from hashlib import sha256
import json
from statistics import fmean

from scripts.evidence_lab import direct_transfer as tr


RANK = ("g1", "g3", "reset", "fixed", "state", "prior4", "calibrated", "nonstrict",
        "common_g1", "common_reset")
SUPERVISOR = ("g0", "g1", "reset", "state", "all")
ROUNDS = range(1, 6)


def _canonical(item):
    return json.dumps(item, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _bank_digest(fits):
    return sha256(_canonical([fits["controls"], fits["offers"]]).encode()).hexdigest()


def _validate(sample, size):
    if (not isinstance(sample, Counter) or sample.total() != size or
            any(type(key) is not tuple or len(key) != 4
                or any(type(v) is not int or abs(v) > 10000 for v in key)
                or type(n) is not int or n < 0 for key, n in sample.items())):
        raise ValueError("Malformed or incomplete numerical sample")


def _replay(histories, batches, masks=None):
    paths = {f"{c}-{a}": [] for c in tr.CHAINS for a in tr.ARMS}
    if set(paths) != set(histories) or any(len(v) != 5 for v in histories.values()):
        raise ValueError("Incomplete decision histories")
    for c in tr.CHAINS:
        blocks = batches[c]
        for g in ROUNDS:
            start = 3*(g-1)
            hide = masks is not None and (c, g) in masks
            for arm in tr.ARMS:
                name = f"{c}-{arm}"
                source = histories[name][g-1]
                if not isinstance(source, dict) or not {"proposed", "error"} <= source.keys():
                    raise ValueError("Missing delivery information")
                offer, error = source["proposed"], source["error"]
                if error is not None and (type(error) is not str or not error.strip()):
                    raise ValueError("Invalid failure status")
                if hide and not error:
                    offer, error = None, "synchronized_withholding"
                event = tr.policy.advance(paths[name], arm, offer, error, blocks[:start], blocks[start:start+3])
                if masks is None:
                    # Slot is a receipt link, not an output of the numerical decision.
                    expected = {k: v for k, v in source.items() if k != "slot"}
                    if _canonical(event) != _canonical(expected):
                        raise ValueError(f"Unmasked decision mismatch: {name} G{g}")
                paths[name].append(event)
    return paths


def freeze(histories, batches, calibration):
    """Verify the original paths first. Hide a whole path-round on any failed delivery.

    A reset path still uses its G1 parent, not its most recent provisional choice.
    Later delivered proposals stay absolute, even if intervening selection changes.
    """
    if set(batches) != set(tr.CHAINS) or any(len(series) != 15 for series in batches.values()):
        raise ValueError("Incomplete training paths")
    for series in batches.values():
        for block in series:
            _validate(block, tr.policy.N)
    _validate(calibration, 24*tr.GROUP)
    unmasked = _replay(histories, batches)
    baseline = tr.fit(unmasked, calibration)
    masks = {}
    for c in tr.CHAINS:
        for g in ROUNDS:
            errors = {arm: unmasked[f"{c}-{arm}"][g-1]["error"] for arm in tr.ARMS}
            if any(errors.values()):
                masks[c, g] = dict(path=c, generation=g, failures={a: e for a, e in errors.items() if e},
                                   withheld=[a for a, e in errors.items() if not e])
    masked = _replay(histories, batches, masks)
    # Only the new checkpoints are eligible for evaluation. Discard replay donors.
    checkpoints = tr.fit(masked, calibration)["checkpoints"]
    events = {}
    for name, path in unmasked.items():
        events[name] = []
        c = int(name.split("-")[0])
        for g, (old, new) in enumerate(zip(path, masked[name], strict=True), 1):
            events[name].append(dict(generation=g, masked=(c, g) in masks,
                                     withheld=(c, g) in masks and old["error"] is None,
                                     error=old["error"], original_action=old["action"],
                                     action=new["action"], gains=new["gains"],
                                     retained_changed=old["retained"] != new["retained"],
                                     judge_changed=old["retained"]["judge"] != new["retained"]["judge"]))
    counts = dict(masked_path_generations=len(masks),
                  logical_failures=sum(len(m["failures"]) for m in masks.values()),
                  withheld_deliveries=sum(len(m["withheld"]) for m in masks.values()))
    return dict(masks=list(masks.values()), counts=counts, events=events,
                unmasked=baseline["checkpoints"], masked=checkpoints, bank_sha256=_bank_digest(baseline))


def _summary(losses, comparisons, outer):
    tests = tr.JUDGE_TESTS if outer else tr.RANK_TESTS
    means = {method: [fmean(fmean(paths[str(c)][g]) for c in tr.CHAINS) for g in tr.G]
             for method, paths in losses.items()}
    gains = {}
    for key in comparisons:
        arm, generation = tests[key]
        target = "common_learn" if key.startswith("common_") else "learn"
        gains[key] = means[arm][generation]-means[target][5]
    return dict(means=means, gain_pp=gains)


def assess(frozen, groups, original, fits):
    """Reproduce every original path-by-group loss, then switch checkpoints only.

    groups contains ordered direct_pairs.episodes Counters for one external year.
    original and fits are the original direct_transfer.assess and fit dictionaries.
    """
    if len(groups) < 3:
        raise ValueError("A complete triple is required")
    for group in groups:
        _validate(group, tr.GROUP)
    if (frozen["bank_sha256"] != _bank_digest(fits)
            or _canonical(frozen["unmasked"]) != _canonical(fits["checkpoints"])):
        raise ValueError("Original calibrated checkpoints or offer bank changed")
    _, banks = tr._donors(fits, groups)
    ranking = {c: groups for c in tr.CHAINS}
    results = {}
    for mode in ("unmasked", "masked"):
        evaluation = dict(controls=fits["controls"], checkpoints=frozen[mode])
        direct = tr._evaluate(evaluation, ranking, False)[0]
        supervisor = tr._evaluate(evaluation, banks, True)[0]
        if mode == "unmasked":
            if direct != original["losses"] or supervisor != original["supervisor"]:
                raise ValueError("Unmasked external loss mismatch")
        results[mode] = dict(ranking=_summary(direct, RANK, False),
                             supervisor=_summary(supervisor, SUPERVISOR, True))
    shift = {}
    for level in ("ranking", "supervisor"):
        before, after = (results[mode][level]["gain_pp"] for mode in ("unmasked", "masked"))
        shift[level] = {k: after[k]-before[k] for k in before}
    return dict(**results, shift_pp=shift, groups=len(groups), triples=len(groups)//3,
                remainder=len(groups)%3, offers_per_triple=tr.OFFERS, counts=frozen["counts"],
                scope="Descriptive synchronized withholding. Failure of any logical arm suppresses "
                      "all delivered proposals at that path and generation. Later observed proposals, "
                      "original donor banks and calibration stay fixed. No missing response is "
                      "reconstructed. Losses are percentage points. Positive gains favor learn G5 "
                      "or its common-start counterpart. Shifts are masked minus unmasked gains.")
