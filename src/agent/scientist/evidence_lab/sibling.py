"""Learning to judge numerical bibliography procedures, with symmetric retention.

Only integer coefficients are executable. Observations are anonymous differences
in screening credit. This experiment is independent of service defaults.
"""
from __future__ import annotations

import json
import numpy as np
from .feedback_attribution import unique

LABELS = "RWA"
LENGTH = {"trial": 6, "keep": 7}
# Equal weight per observed group. History contains 40 groups.
POOLED = {"trial": [20, 1, 0, 0, 0, 0], "keep": [20, 1, 1, 0, 0, 0, 0]}
FIXED = {"trial": [0, 1, 0, 0, 0, 0], "keep": [0, 1, 1, 0, 0, 0, 0]}
PRIOR = {"trial": [1, 0, 0, 0, 0, 0], "keep": [1, 0, 0, 0, 0, 0, 0]}


def validate(rule):
    if type(rule) is not dict or set(rule) != set(LENGTH):
        raise ValueError("Expected trial and keep vectors")
    for name, n in LENGTH.items():
        v = rule[name]
        if (type(v) is not list or len(v) != n or
                any(type(x) is not int or abs(x) > 100 for x in v)):
            raise ValueError("Invalid program coefficient")
    if min(rule["trial"][4:]) < 0:
        raise ValueError("Option values must be nonnegative")
    return rule


def parse(raw):
    if type(raw) is not str or len(raw) > 8000:
        raise ValueError("Invalid response")
    obj = json.loads(raw, object_pairs_hook=unique)
    if (type(obj) is not dict or set(obj) != {"hypothesis", "rationale", "falsifier", "program"}
            or any(type(x) is not str or not x.strip() for x in obj.values())):
        raise ValueError("Missing response field")
    return validate(json.loads(obj["program"], object_pairs_hook=unique))


def observations(x, width):
    if (not isinstance(x, np.ndarray) or x.dtype != np.int64 or x.ndim < 1
            or x.shape[-1] != width or not x.size
            or (x < -10**12).any() or (x > 10**12).any()):
        raise ValueError("Expected bounded signed integer evidence")


def agree(a, b):
    # No products, even at the endpoints of the outer evidence scale.
    return ((a > 0) & (b > 0)) | ((a < 0) & (b < 0))


def admission(rule, early, *, option=True):
    validate(rule)
    observations(early, 3)
    h, a1, a2 = np.moveaxis(early, -1, 0)
    a = 20*(a1+a2)
    x, y, u, v, w, t = rule["trial"]
    score = x*h + y*a + u*h*agree(h, -a) + v*a*agree(a1, a2)
    if option:
        score = score + w*20*abs(a1-a2) + t*abs(h-a)
    return score > 0


def retention(rule, seen):
    validate(rule)
    observations(seen, 5)
    h, a1, a2, b1, b2 = np.moveaxis(seen, -1, 0)
    a, b = 20*(a1+a2), 20*(b1+b2)
    x, y, z, u, v, w, t = rule["keep"]
    return (x*h + y*a + z*b + u*h*agree(h, -a-b)
            + v*a*agree(a1, a2) + w*b*agree(b1, b2)
            + t*(a+b)*agree(a, b))


def decide(rule, rows, *, option=True):
    observations(rows, 7)
    trial = admission(rule, rows[..., :3], option=option)
    keep = retention(rule, rows[..., :5]) > 0
    return trial.astype(np.int64) + (trial & keep)


def gains(rows, actions):
    observations(rows, 7)
    if (actions.shape != rows.shape[:-1] or actions.dtype != np.int64
            or (actions < 0).any() or (actions > 2).any()):
        raise ValueError("Expected R, W, A codes")
    b, c = rows[..., 3:5].sum(axis=-1), rows[..., 5:7].sum(axis=-1)
    return b*(actions > 0) + c*(actions == 2)


def regret(rows, actions):
    actual = gains(rows, actions)
    b, c = rows[..., 3:5].sum(axis=-1), rows[..., 5:7].sum(axis=-1)
    return np.maximum(0, np.maximum(b, b+c)) - actual


def install(parent, proposal, rows):
    """A candidate never controls its own installation. H, A, B, C use disjoint sets."""
    if rows.shape != (8, 48, 7):
        raise ValueError("Expected eight packets of 48 offers")
    if proposal is None:
        return parent, "failed", [0]*8
    before = gains(rows, decide(parent, rows))
    after = gains(rows, decide(proposal, rows))
    diff = (after - before).sum(axis=1)
    evidence = np.array([[20*int(diff[:2].sum()), *diff[2:]]], dtype=np.int64)
    code = int(decide(parent, evidence)[0])
    return (proposal if code == 2 else parent), LABELS[code], diff.tolist()
