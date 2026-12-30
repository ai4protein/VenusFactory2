"""Price all options after their choices. Vectors retain exact numerator sums including ties."""

from collections import Counter
from statistics import stdev

from controls import REFERENCE
from transport import need
from trial import UNIT, cycle

SLOTS = 24
METHOD = 4
GATE = METHOD * SLOTS
GAP = UNIT // 200


def held(data, ids, rotate=False):
    donor = cycle(ids)
    need(all(len(data[j]) == 4 for j in ids))
    return {j: data[donor[j] if rotate else j][3] for j in ids}


def options(questions, payoffs):
    """Every record keeps numerical outcomes for precisely its own legal alternatives."""
    need(questions.keys() == payoffs.keys())
    return {
        j: tuple(tuple(payoffs[j][m] for m in q.methods) for q in qs) for j, qs in questions.items()
    }


def method_values(questions, hidden):
    return options(questions, {j: tuple(map(sum, panel)) for j, panel in hidden.items()})


def score(picks, rewards):
    need(len(rewards) == len(picks) == SLOTS)
    return sum(v[k] for k, v in zip(picks, rewards, strict=True))


def totals(picks, rewards):
    need(picks.keys() == rewards.keys())
    return {j: score(picks[j], r) for j, r in rewards.items()}


def gate_values(questions, bank, rewards):
    payoffs = {j: tuple(score(bank[k][j], r) for k in REFERENCE) for j, r in rewards.items()}
    return options(questions, payoffs)


def top(values):
    return tuple(i for i, x in enumerate(values) if x == max(values))


def unique(values, step):
    winners = top(values)
    if len(winners) == 1 and max(values) - sorted(values)[-2] >= step:
        return winners[0]
    return None


def support(picks, reused, outcomes, displaced, size):
    """Pool at the journal level. Count repeated decisions separately for transparency."""
    need(picks.keys() == reused.keys() == outcomes.keys() == displaced.keys())
    counts = Counter()
    by_unit = Counter()
    gaps = {}
    for j, seq in outcomes.items():
        flags = Counter()
        need(len(seq) == SLOTS)
        for choice, old, y, moved in zip(picks[j], reused[j], seq, displaced[j], strict=True):
            flags["decisions"] += 1
            flags["restore_eligible"] += int(len(y) == 3)
            flags["switch"] += int(choice != old)
            flags["reused_restore"] += int(old == 2)
            flags["optimum_changes"] += int(top(y) != top(moved))
            flags["choice_" + str(choice)] += 1
            flags["informative"] += int(max(y) - min(y) >= GAP * size)
            best = unique(y, GAP * size)
            if best is not None:
                flags["best_" + str(best)] += 1
            if max(y) - y[choice] >= GAP * size:
                flags["error_" + str(choice)] += 1
            if y[0] - y[choice] >= GAP * size:
                flags["harm_" + str(choice)] += 1
        counts.update(flags)
        by_unit.update(k for k, x in flags.items() if x > 0)
        gaps[j] = score(picks[j], seq) - score(reused[j], seq)
    return dict(count=dict(counts), journal=dict(by_unit), paired=list(gaps.values()))


def confirm(stats, late_n):
    """A sensitivity scale from early root contrasts. It is not power for writer effects."""
    n = len(stats)
    need(n == 4)
    units = Counter()
    decisions = Counter()
    waves = Counter()
    pairs = []
    for s in stats:
        units.update(s["journal"])
        decisions.update(s["count"])
        waves.update(k for k, x in s["journal"].items() if x > 0)
        pairs.extend(s["paired"])
    needed = [f"{name}_{i}" for name in ("best", "error") for i in range(3)]
    adequate = (
        all(units[k] >= 8 and waves[k] >= 3 for k in needed)
        and units["optimum_changes"] >= 16
        and units["switch"] >= 16
    )
    dispersion = stdev(pairs)
    return dict(
        available=adequate,
        decisions=dict(decisions),
        journals=dict(units),
        waves=dict(waves),
        paired_n=len(pairs),
        sum_delta=sum(pairs),
        sum_squared=sum(x * x for x in pairs),
        sd_x1000=round(1000 * dispersion),
        scale_x1000=round(2800 * dispersion / late_n**0.5),
    )
