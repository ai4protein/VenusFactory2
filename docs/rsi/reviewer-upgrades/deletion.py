"""Unplanned exploratory sensitivity only. Never changes the primary decision.

Drop both the gates and the offers of one author block. Do not refit, rerun
or replace any decision. Equal-action counts include unavailable slots and
compare action codes, not the resulting costs or the program expressions.
"""

from dataclasses import dataclass, field


_ARMS = ("matched", "reassigned", "absent")
_BLOCKS = range(8)
_CELL = 9 * 48 * 6_000_000**2
_SCALE = 10_000


def _check(ok):
    if not ok:
        raise ValueError("invalid frozen shared decisions or terminal costs")


def _array(data, n):
    _check(type(data) in (list, tuple) and len(data) == n)


def _codes(data, n, width):
    _array(data, n)
    _check(all(type(s) is str and len(s) == width and set(s) <= set("012") for s in data))


@dataclass
class _Pair:
    loss: list = field(default_factory=lambda: [0]*5)
    changes: list = field(default_factory=lambda: [0]*4)


def _period(records, terminal):
    """Accumulate each reviewer-block, offer-block and arm separately."""
    _check(type(records) in (tuple, list) and len(records) > 0)
    _array(terminal, len(records))
    pairs = {(b, donor, arm): _Pair() for b in _BLOCKS for donor in _BLOCKS
             if b != donor for arm in _ARMS}
    for journal, rows in zip(records, terminal, strict=True):
        _check(type(journal) is dict)
        _array(rows, 9)
        for row in rows:
            _array(row, 3)
            _check(all(type(v) is int and 0 <= v <= _CELL//9 for v in row))
        _codes(journal.get("review"), 98, 9)
        _array(journal.get("paths"), 24)
        price = [sum(row[int(k)] for row, k in zip(rows, code, strict=True))
                 for code in journal["review"]]
        for writer, path in enumerate(journal["paths"]):
            _check(type(path) is dict)
            _codes(path.get("shared"), 5, 84)
            b, a = divmod(writer, 3)
            donors = [j for j in _BLOCKS if j != b]
            for slot, votes in enumerate(zip(*path["shared"], strict=True)):
                donor = donors[slot//12]
                cell = pairs[b, donor, _ARMS[a]]
                # An installation selects the external draft. Restoring
                # always selects the same conservative predecessor here.
                options = (price[0], price[2 + 12*donor + slot%12], price[1])
                for g, action in enumerate(votes):
                    cell.loss[g] += options[int(action)]
                    if g and action != votes[g-1]:
                        cell.changes[g-1] += 1
    return len(records), pairs


def _aggregate(periods, keep):
    n = sum(size for size, _ in periods)
    offers = 12 * (len(keep)-1)
    slots = n * len(keep) * offers
    totals, adjacent = {}, {}
    for arm in _ARMS:
        loss = [0]*5
        changes = {b: [0]*4 for b in keep}
        for _, pairs in periods:
            for b in keep:
                for donor in keep:
                    if b == donor:
                        continue
                    pair = pairs[b, donor, arm]
                    for g in range(5):
                        loss[g] += pair.loss[g]
                    for i in range(4):
                        changes[b][i] += pair.changes[i]
        totals[arm] = loss
        adjacent[arm] = []
        for step in zip(*changes.values(), strict=True):
            same = slots - sum(step)
            adjacent[arm].append(dict(same=same, fraction=same/slots,
                                      unchanged_blocks=step.count(0)))
    matched = totals["matched"]
    numerators = {"gate": matched[0] - matched[4]}
    for arm in ("reassigned", "absent"):
        control = totals[arm]
        numerators["change_"+arm] = (matched[1]-matched[4]) - (control[1]-control[4])
        numerators["final_"+arm] = control[4] - matched[4]
    gains = {name: _SCALE*v/(slots*_CELL) for name, v in numerators.items()}
    return dict(journals=n, blocks=len(keep), offers_per_block=offers, slots=slots,
                gains=gains, adjacent=adjacent)


def summarize(decisions, terminal):
    """Return the full slate and eight complete deletions, pooled and by period.

    Slots are per arm and generation. Adjacent lists start at G0 to G1.
    Gains are Brier reductions times 10000, positive in favor of matched.
    Period pooling weights each journal equally, including for unchanged blocks.
    """
    _check(type(decisions) is dict)
    _array(decisions.get("periods"), 2)
    _array(terminal, 2)
    periods = [_period(p, t) for p, t in zip(decisions["periods"], terminal, strict=True)]

    def report(keep):
        return dict(overall=_aggregate(periods, keep),
                    periods=[_aggregate([p], keep) for p in periods])

    return dict(exploratory=True, changes_primary_decision=False, scale=_SCALE,
                full=report(_BLOCKS),
                deletions=[dict(deleted=b, **report([j for j in _BLOCKS if j != b]))
                           for b in _BLOCKS])
