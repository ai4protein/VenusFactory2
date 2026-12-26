"""Descriptive reselection of a fixed stream of absolute development offers."""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
from fractions import Fraction
import json
from statistics import fmean

from src.agent.scientist.evidence_lab import direct_review as policy


METHODS = ("inherit", "fixed", "initial", "all")
CHAINS = tuple(map(str, range(1, 7)))
GROUP = 144


def _sample(block, size):
    if (not isinstance(block, dict) or any(type(key) is not tuple or len(key) != 4
            or any(type(x) is not int or abs(x) > 10000 for x in key)
            or type(n) is not int or n <= 0 for key, n in block.items())
            or sum(block.values()) != size):
        raise ValueError("Invalid numerical sample")


def _ordered(path, chain):
    if type(path) is not list or len(path) != 5:
        raise ValueError("Missing learning stream")
    for g, event in enumerate(path, 1):
        if type(event) is not dict or not {"proposed", "error"} <= event.keys():
            raise ValueError("Missing offer")
        proposed, error = event["proposed"], event["error"]
        if error is None:
            # The proposal must be a legal absolute program even if never selected.
            policy.parse(json.dumps(dict(hypothesis="h", rationale="r", falsifier="f",
                                         program=json.dumps(proposed, allow_nan=False))))
        elif type(error) is not str or not error.strip() or proposed is not None:
            raise ValueError("Ambiguous delivery failure")
        if "slot" in event and event["slot"] not in {f"g{g}-c{chain}-{a}" for a in policy.ARMS}:
            raise ValueError("Wrong source path or generation")


def _replay(parent, judge, event, past, fresh, g):
    offered = event["proposed"]
    old = policy.fit(parent, past)
    new = None if offered is None else policy.fit(offered, past)
    challenger = (new or old)["rule"]
    deltas, gains = [], []

    def observe(block):
        delta = policy.loss(old["rule"], block)-policy.loss(challenger, block)
        deltas.append(delta)
        gains.append(round(Fraction(delta, 2*policy.N)))

    observe(fresh[0])
    observe(fresh[1])
    if offered is None:
        action = "failed"
    elif g == 1:
        action = "initialize"
    else:
        action = "accept" if judge is None else policy.verdict(judge, *gains)
    approved = action in ("accept", "initialize")
    retained = offered if approved else parent
    observe(fresh[2])
    applied = [old["rule"], challenger if approved or action == "rollback" else old["rule"],
               challenger if approved else old["rule"]]
    return dict(before=parent, proposed=offered, incumbent=old, proposal=new, deltas=deltas,
                gains=gains, action=action, retained=retained, cells=policy.summarize(applied, fresh),
                error=event["error"])


def refit(histories, batches, calibration):
    """Select versions on A/B first. Freeze calibrated retrieval rules for G0 to G5.

    'judge' is the acting supervisor, null for unconditional adoption. 'source' is
    the generation of the selected offer, zero for the neutral initial program.
    """
    _sample(calibration, 24*GROUP)
    result = {m: {} for m in METHODS}
    cache = {}

    def checkpoint(program, source, judge, action, gains):
        key = tuple(program["seed"]), tuple(program["axis"])
        if key not in cache:
            cache[key] = policy.fit(program, calibration)
        model = cache[key]
        return deepcopy(dict(rule=model["rule"], step=model["step"], action=action,
                             judge=judge, gains=gains, source=source, retained=program,
                             retained_judge=program["judge"]))

    for chain in CHAINS:
        path = histories.get(chain+"-learn")
        _ordered(path, chain)
        blocks = batches.get(int(chain))
        if not isinstance(blocks, (tuple, list)) or len(blocks) != 15:
            raise ValueError("Incomplete development batches")
        for block in blocks:
            _sample(block, policy.N)
        for method in METHODS:
            parent, source = policy.INITIAL, 0
            stream = [checkpoint(parent, source, policy.OUTER, "baseline", None)]
            for g, event in enumerate(path, 1):
                judge = policy.OUTER
                if g > 1:
                    judge = dict(inherit=parent["judge"], fixed=policy.OUTER,
                                 initial=stream[1]["retained_judge"], all=None)[method]
                start = 3*(g-1)
                past = policy.last_batch(blocks[:start])
                replay = _replay(parent, judge, event, past, blocks[start:start+3], g)
                if method == "inherit":
                    # Slot is a physical request identifier shared across arms.
                    original = {k: v for k, v in event.items() if k != "slot"}
                    if json.dumps(replay, sort_keys=True) != json.dumps(original, sort_keys=True):
                        raise ValueError(f"Inherited replay mismatch on path {chain} G{g}")
                parent = replay["retained"]
                if replay["action"] in ("initialize", "accept"):
                    source = g
                stream.append(checkpoint(parent, source, judge, replay["action"], replay["gains"]))
            result[method][chain] = stream
    return dict(checkpoints=result)


def _changes(target, other, sample):
    """Report replacements and agreement without treating identical programs as new."""
    a, b = target[-1], other[-1]
    counts = Counter(opportunities=0, changed=0, trial_changed=0, continuation_changed=0,
                     review_changed_same_trial=0, saved=0, lost=0)
    for (h, x, y, z), n in sample.items():
        trial, keep = policy.act(a["rule"], h, x, y)
        t, k = policy.act(b["rule"], h, x, y)
        gain = (trial-t)*y+(keep-k)*z
        counts["opportunities"] += n
        counts["changed"] += n*((trial, keep) != (t, k))
        counts["trial_changed"] += n*(trial != t)
        counts["continuation_changed"] += n*(keep != k)
        counts["review_changed_same_trial"] += n*(trial and t and keep != k)
        counts["saved"] += n*max(gain, 0)
        counts["lost"] += n*max(-gain, 0)
    generations = [g for g in range(2, 6) if target[g]["action"] != other[g]["action"]]
    return dict(counts, different_generations=generations, decisions_changed=len(generations),
                source_changed=int(a["source"] != b["source"]),
                program_changed=int(a["retained"] != b["retained"]),
                rule_changed=int(a["rule"] != b["rule"]),
                gain_pp=(counts["saved"]-counts["lost"])/(200*counts["opportunities"]))


def assess(refitted, groups, original):
    """Score retrieval only. Positive paired gains favor inherited selection."""
    if not groups:
        raise ValueError("Missing external groups")
    pooled = Counter()
    for group in groups:
        _sample(group, GROUP)
        pooled.update(group)
    checks = refitted["checkpoints"]
    if set(checks) != set(METHODS) or any(set(paths) != set(CHAINS) for paths in checks.values()):
        raise ValueError("Wrong supervisors or paths")
    cache, losses, means = {}, {}, {}
    for method in METHODS:
        paths = losses[method] = {}
        for chain in CHAINS:
            stream = checks[method][chain]
            if len(stream) != 6 or stream[:2] != checks["inherit"][chain][:2]:
                raise ValueError("Incomplete checkpoints or unequal initialization")
            curve = paths[chain] = []
            for checkpoint in stream:
                rule = tuple(checkpoint["rule"])
                if rule not in cache:
                    cache[rule] = [policy.loss(rule, block)/(200*GROUP) for block in groups]
                curve.append(list(cache[rule]))
        means[method] = [fmean(fmean(curve[g]) for curve in paths.values()) for g in range(6)]
    if losses["inherit"] != original["losses"]["learn"]:
        raise ValueError("Inherited external retrieval loss mismatch")
    differences = {}
    for method in METHODS[1:]:
        pairs = {c: _changes(checks["inherit"][c], checks[method][c], pooled) for c in CHAINS}
        totals = {key: sum(pair[key] for pair in pairs.values()) for key in pairs["1"]
                  if key not in ("different_generations", "gain_pp")}
        gain = (totals["saved"]-totals["lost"])/(200*totals["opportunities"])
        if abs(gain-(means[method][5]-means["inherit"][5])) > 1e-10:
            raise ValueError("Action and loss accounting disagree")
        differences[method] = dict(totals, by_path=pairs, gain_pp=gain,
                                   paths_changed=sum(bool(v["changed"]) for v in pairs.values()))
    return dict(losses=losses, means=means, differences=differences,
                scope="Retrieval loss in percentage points. Positive gains favor inherit. "
                      "Decision differences count G2 to G5, all version and ranking differences "
                      "use G5. Saved and lost are summed basis points. Counterfactuals keep "
                      "the actual offers fixed and do not simulate new model responses.")
