"""Post-hoc loss bounds for the complete integer supervisor family.

Only scalar optima are retained. External outcomes must never feed a fit,
retained checkpoint, proposal, threshold choice or confirmatory comparison.
"""
from collections import Counter, defaultdict
from itertools import accumulate

from scripts.evidence_lab import direct_transfer as tr


THRESHOLDS = range(-100, 101)
WEIGHTS = range(101)
REFERENCES = ("g0", "g1", "reset", "state", "all")


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _minimum(sample, gates=THRESHOLDS, weights=WEIGHTS, cuts=THRESHOLDS):
    """Exact integer loss, with no argmin. Smaller contiguous grids support tests.

    Sweep the gate downward. Every newly admitted offer adds its B gain
    regardless of the continuation threshold. Its C gain applies to a prefix
    of cuts. A suffix sum over prefix lengths evaluates all cuts at once.
    """
    _check(all(isinstance(r, range) and len(r) and r.step == 1 for r in (gates, weights, cuts)),
           "Expected nonempty ascending unit-step grids")
    baseline = 0
    trial, final = Counter(), Counter()
    trial[len(gates)] = 0  # Include the highest gate even when it admits no changes.
    for (_, a, b, c), n in sample.items():
        baseline += n*(max(0, b)+max(0, c))
        # Exactly the gates strictly below a admit this offer.
        width = min(len(gates), a-gates.start)
        if width > 0:
            trial[width] += n*b
            final[width, a, b] += n*c
    additions = defaultdict(list)
    for (width, a, b), value in final.items():
        if value:
            additions[width].append((a-b, 100*b, value))
    levels = [(trial[i], additions[i]) for i in sorted(trial, reverse=True)]
    best = None
    for weight in weights:
        # Index 0 represents a contribution valid even for the maximum cut.
        # Every partial sum corresponds to an actual cut, including when all
        # admissible cuts force continuation into negative C.
        histogram = [0]*len(cuts)
        earned = 0
        for b_total, entries in levels:
            earned += b_total
            for slope, intercept, value in entries:
                # Largest integer k satisfying 100*k < score, also for negatives.
                largest = (intercept+weight*slope-1)//100
                if largest >= cuts.start:
                    histogram[max(0, cuts.stop-1-largest)] += value
            reward = earned+max(accumulate(histogram))
            if best is None or reward > best:
                best = reward
    return baseline-best


def _floors(sample):
    """Perfect hindsight and unrestricted mappings at the same information times."""
    trial, review = Counter(), Counter()
    baseline = hindsight = 0
    for (h, a, b, c), n in sample.items():
        _check(h == 0 and type(n) is int and n > 0, "Malformed supervisory opportunity")
        baseline += n*(max(0, b)+max(0, c))
        hindsight += n*max(0, b, b+c)
        trial[a] += n*b
        review[a, b] += n*c
    for (a, _), net in review.items():
        trial[a] += max(0, net)
    return baseline-hindsight, baseline-sum(max(0, net) for net in trial.values())


def _references(fits, original, path, bank):
    """Reconcile every triple, including the actual learned G5 rule."""
    costs = {}
    for name in (*REFERENCES, "learn"):
        method, generation = ("learn", 5) if name == "learn" else tr.JUDGE_TESTS[name]
        judge = None if name == "all" else fits["checkpoints"][f"{path}-{method}"][generation]["judge"]
        if judge is not None:
            _check(len(judge) == 3 and all(type(v) is int and v in choices
                   for v, choices in zip(judge, (THRESHOLDS, WEIGHTS, THRESHOLDS))), "Invalid supervisor")
        vector = original["supervisor"][method][str(path)][generation]
        _check(len(vector) == len(bank), "Supervisory triple count changed")
        total = 0
        for expected, sample in zip(vector, bank, strict=True):
            loss = 0
            for (_, a, b, c), n in sample.items():
                action = "accept" if judge is None else tr.policy.verdict(judge, a, b)
                paid = (action != "reject")*b+(action == "accept")*c
                loss += n*(max(0, b)+max(0, c)-paid)
            _check(loss/(200*tr.OFFERS) == expected, f"Reference mismatch on path {path} for {name}")
            total += loss
        costs[name] = total
    return costs


def _summary(cost, references, n):
    # The strict margin is 0.01 pp, i.e. two integer basis points per offer
    # before dividing by the two periods. Never compare rounded display values.
    gains = {k: references[k]-cost for k in REFERENCES}
    possible = {k: v > 2*n for k, v in gains.items()}
    return dict(cost=cost, loss_pp=cost/(200*n),
                max_gain_pp={k: v/(200*n) for k, v in gains.items()},
                can_exceed_0_01_pp=possible, can_clear_all=all(possible.values()))


def analyse(fits, groups, original):
    """Return descriptive point ceilings on the original fixed 80-offer banks."""
    _check(len(groups) >= 3, "Need at least one complete triple")
    for group in groups:
        _check(isinstance(group, Counter) and group.total() == tr.GROUP
               and all(type(k) is tuple and len(k) == 4 and type(n) is int and n >= 0
                       and all(type(v) is int and abs(v) <= 10000 for v in k)
                       for k, n in group.items()), "Invalid group")
    _, banks = tr._donors(fits, groups)
    size = tr.OFFERS*(len(groups)//3)
    n = len(tr.CHAINS)*size
    combined, totals, by_path = Counter(), Counter(), {}
    failed = {k: sum(r["action"] == "failed" for r in rows) for k, rows in fits["offers"].items()}
    future = floor = independent = 0
    for path in tr.CHAINS:
        sample = Counter()
        for block in banks[path]:
            sample.update(block)
        _check(sample.total() == size, "Path exposure changed")
        refs = _references(fits, original, path, banks[path])
        perfect, relaxed = _floors(sample)
        minimum = _minimum(sample)
        _check(0 <= perfect <= relaxed <= minimum, "Invalid lower bound ordering")
        # Unconditional adoption need not be representable by a bounded gate.
        _check(all(v >= minimum for k, v in refs.items() if k != "all")
               and refs["all"] >= relaxed, "Observed loss below its empirical floor")
        by_path[str(path)] = dict(_summary(minimum, refs, size), opportunities=size,
                                  future_pp=perfect/(200*size), floor_pp=relaxed/(200*size),
                                  failed_offers_per_triple=sum(failed.values())-failed[str(path)])
        future += perfect
        floor += relaxed
        independent += minimum
        totals.update(refs)
        combined.update(sample)
    upper = original["upper"]["supervisor"]
    _check(combined.total() == upper["opportunities"] == n and upper["future"] == future
           and upper["floor"] == upper["without_prior"] == floor, "Relaxed floor mismatch")
    for key, raw in (("future", future), ("floor", floor), ("without_prior", floor)):
        _check(upper[key+"_pp"] == raw/(200*n), "Relaxed floor units mismatch")
    shared = _minimum(combined)
    _check(independent <= shared, "Shared rule below separate optima")
    # G0 is common to all paths. The other learned controls can differ by path.
    _check(shared <= totals["g0"], "Shared optimum worse than common G0")
    return dict(opportunities=n, offers_per_triple=tr.OFFERS, triples=len(groups)//3,
                remainder=len(groups)%3, grid_size=len(THRESHOLDS)**2*len(WEIGHTS),
                failed_donor_slots=sum(failed.values()), by_path=by_path,
                future_pp=future/(200*n), floor_pp=floor/(200*n),
                reference_pp={k: v/(200*n) for k, v in totals.items()},
                independent=_summary(independent, totals, n), shared=_summary(shared, totals, n),
                scope="Post-hoc loss bounds on these fixed paths, offers and outcomes. "
                      "Future sees C before admission. Floor allows unrestricted decisions "
                      "using A and then A,B. Independent permits one bounded supervisor per "
                      "target path. Shared requires one bounded supervisor across paths. "
                      "The point margin uses strict improvement above 0.01 pp. Clearing it "
                      "does not imply statistical support, prospective selection or transfer. "
                      "Failed and repeated donor slots retain their full weight.")
