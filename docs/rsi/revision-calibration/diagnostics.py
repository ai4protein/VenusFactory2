"""Post-decision descriptions of closed screening episodes.

Each action is compared with the current list, except retention, which is
compared with the better available switch. With neither switch available,
forced retention has zero margin and counts as a nondistinct tie. Positive,
zero and negative contrasts give strict success, tie and error. An unchosen switch is missed
if it beats the executed action, even when the executed switch was helpful.
Misses can overlap each other and errors. Regret uses the best action once.

Support counts are raw episodes and journals with at least one occurrence.
Rates and costs give each journal equal weight, first averaging over *all*
its episodes. The explicitly conditional error rate instead averages each
choosing journal's error fraction among its choices of that action.
"""

from fractions import Fraction
from typing import NamedTuple


_OPTIONS = {"retain": "current", "accept": "proposal", "rollback": "previous"}
_KEYS = {"action", "truth", *_OPTIONS.values()}


class _Row(NamedTuple):
    action: str
    hits: dict
    margin: dict
    distinct: dict

    @property
    def selected(self):
        return self.hits[self.action]

    @property
    def change(self):
        return self.selected - self.hits["retain"]


def _require(ok):
    if not ok:
        raise ValueError("Invalid closed screening episode or journal structure")


def _score(record):
    _require(type(record) is dict and record.keys() == _KEYS)
    action, truth = record["action"], record["truth"]
    _require(type(action) is str and action in _OPTIONS)
    _require(type(truth) is list and len(truth) == 8
             and all(type(x) is int and x in (0, 1) for x in truth))
    pairs = {}
    for name, field in _OPTIONS.items():
        pair = record[field]
        if name != "retain" and pair is None:
            continue
        _require(type(pair) is list and len(pair) == 2
                 and all(type(i) is int and 0 <= i < 8 for i in pair)
                 and pair[0] != pair[1])
        pairs[name] = frozenset(pair)
    _require(action in pairs)
    hits = {name: sum(truth[i] for i in pair) for name, pair in pairs.items()}
    switches = [name for name in hits if name != "retain"]
    margin = {name: hits[name] - hits["retain"] for name in switches}
    best_switch = max((hits[name] for name in switches), default=hits["retain"])
    margin["retain"] = hits["retain"] - best_switch
    distinct = {name: pairs[name] != pairs["retain"] for name in switches}
    distinct["retain"] = any(distinct.values())
    return _Row(action, hits, margin, distinct)


def _mean(values):
    return sum(values, Fraction()) / len(values)


def _equal(groups, value):
    return float(_mean([_mean([value(row) for row in group]) for group in groups]))


def _support(groups, predicate):
    counts = [sum(predicate(row) for row in group) for group in groups]
    rates = [Fraction(n, len(g)) for n, g in zip(counts, groups, strict=True)]
    return dict(episodes=sum(counts), journals=sum(n > 0 for n in counts),
                rate=float(_mean(rates)))


def _action(groups, name):
    """Distinct switches change the unordered selected pair relative to holding.

    A retention is distinct if any available switch would change the pair.
    Identical lists stay in the comparison as ties.
    """
    chosen_rates = []
    for group in groups:
        chosen = [r.margin[name] for r in group if r.action == name]
        if chosen:
            chosen_rates.append(Fraction(sum(v < 0 for v in chosen), len(chosen)))
    return dict(
        available=_support(groups, lambda r: name in r.hits),
        distinct=_support(groups, lambda r: r.distinct.get(name, False)),
        opportunity_gain=_support(groups, lambda r: name in r.margin and r.margin[name] > 0),
        opportunity_tie=_support(groups, lambda r: name in r.margin and r.margin[name] == 0),
        opportunity_harm=_support(groups, lambda r: name in r.margin and r.margin[name] < 0),
        chosen=_support(groups, lambda r: r.action == name),
        success=_support(groups, lambda r: r.action == name and r.margin[name] > 0),
        tie=_support(groups, lambda r: r.action == name and r.margin[name] == 0),
        error=_support(groups, lambda r: r.action == name and r.margin[name] < 0),
        mean_error_cost=_equal(groups, lambda r: max(0, -r.margin[name])
                               if r.action == name else 0),
        error_rate_when_chosen=float(_mean(chosen_rates)) if chosen_rates else None,
    )


def _missed(groups, name):
    def cost(row):
        if name not in row.hits or row.action == name:
            return 0
        return max(0, row.hits[name] - row.selected)

    return dict(unchosen=_support(groups, lambda r: name in r.hits and r.action != name),
                missed=_support(groups, lambda r: cost(r) > 0),
                mean_cost=_equal(groups, cost))


def _number(x):
    return None if x is None else float(x)


def _changes(groups):
    """Unbalanced one-way ANOVA on episode differences, using the pooled
    grand mean for ANOVA only. Retain negative moment estimates. Undefined
    ICCs have a null estimate and explicit reason. The journal variance
    describes observed journal means and is not a fitted variance component.
    """
    j = len(groups)
    sizes = [len(g) for g in groups]
    n = sum(sizes)
    sums = [sum(r.change for r in g) for g in groups]
    means = [Fraction(s, m) for s, m in zip(sums, sizes, strict=True)]
    grand = _mean(means)
    journal_var = sum((m - grand) ** 2 for m in means) / (j - 1) if j > 1 else None
    pooled = Fraction(sum(sums), n)
    between = sum(len(g) * (m - pooled) ** 2 for g, m in zip(groups, means, strict=True))
    within = sum((r.change - m) ** 2 for g, m in zip(groups, means, strict=True) for r in g)
    msb = between / (j - 1) if j > 1 else None
    msw = within / (n - j) if n > j else None
    n0 = Fraction(n * n - sum(m * m for m in sizes), n * (j - 1)) if j > 1 else None
    estimate = reason = None
    if j == 1:
        reason = "one_journal"
    elif n == j:
        reason = "no_within_journal_degrees_of_freedom"
    elif msb == msw == 0:
        reason = "constant_change"
    else:
        estimate = (msb - msw) / (msb + (n0 - 1) * msw)
    hist = {str(d): _support(groups, lambda r: r.change == d) for d in range(-2, 3)}
    return dict(
        histogram={k: x["episodes"] for k, x in hist.items()},
        equal_journal_histogram={k: x["rate"] for k, x in hist.items()},
        journal_variance=_number(journal_var),
        episode_variance=_number((between + within) / (n - 1) if n > 1 else None),
        icc=dict(estimate=_number(estimate), reason=reason, ms_between=_number(msb),
                 ms_within=_number(msw), n0=_number(n0)),
    )


def describe(journals):
    """Summarize paired hit changes on the same eight slots in each episode.

    Either proposal or previous may be None, removing that switch entirely.
    The caller must verify installed history, disjointness and decision timing.
    The concentration index uses episode shares, not inferential sample sizes.
    """
    _require(type(journals) is list and journals)
    _require(all(type(g) is list and g for g in journals))
    groups = [[_score(record) for record in group] for group in journals]
    sizes = [len(group) for group in groups]
    n = sum(sizes)
    return dict(
        journals=len(groups), episodes=n,
        concentration=dict(smallest=min(sizes), largest=max(sizes),
                           largest_share=max(sizes) / n,
                           sum_squared_shares=sum(m * m for m in sizes) / (n * n)),
        means=dict(current_hits=_equal(groups, lambda r: r.hits["retain"]),
                   selected_hits=_equal(groups, lambda r: r.selected),
                   best_available_hits=_equal(groups, lambda r: max(r.hits.values())),
                   change=_equal(groups, lambda r: r.change),
                   regret=_equal(groups, lambda r: max(r.hits.values()) - r.selected),
                   error_cost=_equal(groups, lambda r: max(0, -r.margin[r.action]))),
        actions={name: _action(groups, name) for name in _OPTIONS},
        missed={name: _missed(groups, name) for name in ("accept", "rollback")},
        change=_changes(groups),
    )
