"""Past-block fitting of a single, integer veto threshold. No model calls."""
from __future__ import annotations

from collections import defaultdict
from itertools import permutations
from math import ceil, fsum, perm

from .governance_transfer import act


def fit(incumbent, blocks):
    """Minimize equally weighted regret over all integer cutpoints.

    A shadow audit can supply the cost of early rejection even when the
    historical decision never reached its second stage.
    """
    if not blocks:
        return dict(rule=incumbent, gain=0., avoided=0., missed=0., changed=0., trials=0)
    changes = defaultdict(list)
    trials = 0
    for panel in blocks:
        if not panel:
            raise ValueError("Empty panel")
        for pair in panel:
            if len(pair) < 3:
                raise ValueError("Not enough distinct families")
            n = perm(len(pair), 3)
            trials += n
            w = 1 / (len(blocks)*len(panel)*n)
            for x, y, d in permutations(pair, 3):
                if act(incumbent, x, y) != "accept":
                    continue
                threshold = ceil(x*10000 - 1e-9)
                if incumbent["gate"] < threshold <= 1000:
                    changes[threshold].append((w, d))
    total, best, gate = 0., 0., incumbent["gate"]
    for threshold, matched in sorted(changes.items()):
        total -= fsum(w*d for w, d in matched)
        if total > best + 1e-12:
            best, gate = total, threshold
    affected = [p for t, pairs in changes.items() if t <= gate for p in pairs]
    return dict(rule=dict(incumbent, gate=gate), gain=best,
                avoided=fsum(w*max(0., -d) for w, d in affected),
                missed=fsum(w*max(0., d) for w, d in affected),
                changed=fsum(w for w, d in affected), trials=trials)
