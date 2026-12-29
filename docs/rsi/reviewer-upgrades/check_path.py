"""Independent path check on frozen offers and nonterminal evidence only."""
from functools import lru_cache

from pathways import Move, Selector, Version


_RAW = Selector(dict(install="a", restore="r"))
_NARROW = Selector(dict(install=["sub", "a", "s"], restore=["sub", "r", "t"]))
_FIXED = {"audit": _RAW, "shrunk": _NARROW}


def _require(ok):
    if not ok:
        raise ValueError("Inconsistent reviewer path")


@lru_cache(maxsize=4096)
def _gate(rule, install, restore):
    # Keep wins any zero tie. Removing a branch cannot promote it to a win.
    if install and restore:
        return rule
    data = rule.export()
    return Selector({"install": data["install"] if install else 0,
                     "restore": data["restore"] if restore else 0})


def _check(panel, stack, offer, pos, mode, move):
    _require(type(move) is Move and type(move.status) is str and type(move.chosen) is int)
    _require(type(move.alternatives) is tuple and len(move.alternatives) == 3)
    _require(all(k is None or type(k) is int for k in move.alternatives))
    _require(offer is None or type(offer) is Version)
    current, (reviewer, gate) = stack[-1]
    choices = [current, None, None]
    selected = 0
    if offer is None:
        status = "failed"
    elif (offer.review, offer.gate) == (reviewer, gate):
        status = "repeat"
    else:
        # Only the active stack matters. A popped pair can be installed anew.
        pair = (offer.review, offer.gate)
        if all(v != pair for _, v in stack):
            choices[1] = pos
        previous = None
        if len(stack) > 1:
            choices[2], (previous, _) = stack[-2]
        if mode == "install":
            selected = int(choices[1] is not None)
        else:
            x = panel.inputs(reviewer, offer.review, previous)
            gate = _FIXED.get(mode, gate)
            selected = _gate(gate, choices[1] is not None, choices[2] is not None).choose(x)
        status = ("keep", "install", "restore")[selected]
    _require(choices[selected] is not None and move.status == status)
    _require(move.chosen == selected and move.alternatives == tuple(choices))
    return selected


def verify(panel, offers, mode, moves, followups=(), probes=()):
    """Validate four revisions and optionally the entire native external slate.

    Each external slot sees the same G4 stack and uses virtual position five.
    Return True on agreement, raising ValueError on any inconsistent record.
    """
    _require(type(mode) is str and mode in ("native", "install", "audit", "shrunk"))
    _require(all(type(s) in (tuple, list) for s in (offers, moves, followups, probes)))
    _require(len(offers) == len(moves) == 4)
    _require(len(probes) == len(followups) and (not probes or (mode == "native" and len(probes) == 84)))
    stack = [(0, (_RAW, _RAW))]
    for pos, (offer, move) in enumerate(zip(offers, moves, strict=True), 1):
        action = _check(panel, stack, offer, pos, mode, move)
        if action == 1:
            stack.append((pos, (offer.review, offer.gate)))
        elif action == 2:
            stack.pop()
    for probe, recorded in zip(probes, followups, strict=True):
        _check(panel, stack, probe, 5, mode, recorded)
    return True
