"""Independent exact reconstruction of the four development screen flags."""

from fractions import Fraction
from itertools import product
from typing import NamedTuple


_BLOCKS = range(13)
_LINES = range(3)
_ACTIONS = range(3)
_LIVE = ("neither", "generate", "approve", "both", "disabled", "hold",
         "accept", "rollback")
_FORK = ("neither", "generate", "approve", "both")


class _Value(NamedTuple):
    total: Fraction
    terminal: Fraction


class _Decision(NamedTuple):
    choice: int
    audit: tuple

    @property
    def value(self):
        return self.audit[self.choice]

    def advantage(self, action):
        """Signed V against holding for switches, best alternative for hold."""
        selected = self.audit[action]
        _require(selected is not None)
        if action:
            return selected.total - self.audit[0].total
        others = (v.total for v in self.audit[1:] if v is not None)
        return selected.total - max(others, default=selected.total)


def _require(condition):
    if not condition:
        raise ValueError("Invalid or incomplete development screen")


def _value(slot):
    if slot is None:
        return None
    _require(type(slot) is list and len(slot) == 4 and all(type(x) is str for x in slot))
    first, second, terminal, _ = map(Fraction, slot)
    return _Value(first + second + terminal, terminal)


def _index(records):
    _require(type(records) is list)
    spine, fork, live = {}, {}, {}
    for item in records:
        _require(type(item) is dict)
        b, line, g, prior, shift, choice = (
            item.get(k) for k in ("b", "l", "g", "prior", "shift", "choice")
        )
        _require(all(type(x) is int for x in (b, line, g, prior, shift, choice)))
        _require(b in _BLOCKS and line in _LINES and choice in _ACTIONS)
        kind, arm, audit = (item.get(k) for k in ("kind", "arm", "audit"))
        _require(type(arm) is str and type(audit) is list and len(audit) == 3)
        row = _Decision(choice, tuple(map(_value, audit)))
        _require(row.audit[0] is not None and row.value is not None)
        if kind == "spine":
            _require(g in (1, 2, 3) and choice == 1)
            table, key = spine, (b, line, g)
        elif kind == "fork":
            _require(g in (3, 4) and prior in _ACTIONS and arm in _FORK)
            _require(shift in _BLOCKS if arm == "both" else shift == 0)
            table, key = fork, (b, line, g, prior, arm, shift)
        else:
            _require(kind == "live" and g in (1, 2, 3, 4) and arm in _LIVE)
            table, key = live, (b, line, g, arm)
        _require(key not in table)
        table[key] = row

    # Unique keys within the allowed domains plus exact sizes imply full grids.
    n = len(_BLOCKS) * len(_LINES)
    _require(len(spine) == n * 3 and len(live) == n * 4 * len(_LIVE))
    _require(len(fork) == n * 2 * len(_ACTIONS) * (3 + len(_BLOCKS)))
    return spine, fork, live


def _matched(spine, fork):
    errors = [set() for _ in _ACTIONS]
    changed = [set() for _ in _ACTIONS]
    beneficial = set()
    pooled = {3: Fraction(), 4: Fraction()}
    future = True
    for prior in _ACTIONS:
        # Equal denominators across arms and across the two next-step indices.
        gains = [Fraction() for _ in range(4)]
        for b, line, g in product(_BLOCKS, _LINES, (3, 4)):
            signed = spine[b, line, g - 1].advantage(prior)
            both = fork[b, line, g, prior, "both", 0]
            neither = fork[b, line, g, prior, "neither", 0]
            rotated = fork[b, line, g, prior, "both", 1]
            if signed < 0:
                errors[prior].add(b)
                if both.choice != neither.choice:
                    changed[prior].add(b)
            if prior == 2 and signed > 0:
                beneficial.add(b)
            pooled[g] += both.value.total - neither.value.total
            for i, base in enumerate((neither, rotated)):
                gains[2 * i] += both.value.total - base.value.total
                gains[2 * i + 1] += both.value.terminal - base.value.terminal
        future = future and min(gains) > 0
    coverage = (all(len(x) >= 8 for x in errors) and len(beneficial) >= 8
                and all(len(x) >= 4 for x in changed))
    return coverage, future and pooled[4] > pooled[3]


def _autonomous(live, direct):
    _require(type(direct) is list and len(direct) == len(_BLOCKS))
    fixed = {}
    for b, block in enumerate(direct):
        _require(type(block) is list and len(block) == 4)
        for g, row in enumerate(block, 1):
            _require(type(row) is list and len(row) == 3)
            _require(all(type(hit) is int and 0 <= hit <= 2 for hit in row))
            fixed[b, g] = _Value(Fraction(sum(row)), Fraction(row[2]))

    errors = [set() for _ in _ACTIONS]
    beneficial = False
    totals = {arm: Fraction() for arm in (*_LIVE, "direct")}
    terminals = totals.copy()
    for b, line, g in product(_BLOCKS, _LINES, range(1, 5)):
        executed = live[b, line, g, "both"]
        signed = executed.advantage(executed.choice)
        if g < 4 and signed < 0:
            errors[executed.choice].add(b)
        if executed.choice == 2 and signed > 0:
            beneficial = True
        if g == 1:
            continue
        for arm in totals:
            # Each line gets the same fixed benchmark in this block and step.
            value = fixed[b, g] if arm == "direct" else live[b, line, g, arm].value
            totals[arm] += value.total
            terminals[arm] += value.terminal
    natural = beneficial and all(len(x) >= 4 for x in errors)
    useful = (all(totals["both"] > totals[arm] and terminals["both"] > terminals[arm]
                  for arm in ("neither", "hold", "disabled", "direct"))
              and all(totals[arm] > totals["neither"] for arm in ("generate", "approve")))
    return natural, useful


def compute(records, direct):
    """Check the feasibility rules on complete JSON arrays, in any record order."""
    spine, fork, live = _index(records)
    coverage, future = _matched(spine, fork)
    natural, useful = _autonomous(live, direct)
    return dict(coverage=coverage, future=future, natural=natural, useful=useful)
