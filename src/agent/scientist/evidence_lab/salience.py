"""Editors and trial decisions for an offline bibliographic calibration study.

A program is data. No imported functions, model-supplied code, external tools
or test outcomes are available to the expression evaluator.
"""
from __future__ import annotations

import json
import numpy as np

from .screening import unique

FIELDS = {"edit": frozenset("dmnNuvk"), "trial": frozenset("as"), "keep": frozenset("asbt")}
ARITY = {"add": 2, "sub": 2, "mul": 2, "div": 2, "min": 2, "max": 2,
         "abs": 1, "neg": 1, "pos": 3}
DEFAULT = dict(edit=["mul", 0.25, "d"], trial="a", keep=["add", "a", "b"])
MAX_NODES = 47
LIMIT = 10**6
SCALE = 10**9


def _size(tree, variables, depth):
    if depth > 10:
        raise ValueError("Expression too deep")
    if type(tree) is str and tree in variables:
        return 1
    if type(tree) in (float, int) and -1000 <= tree <= 1000:
        return 1
    if (type(tree) is not list or not tree or type(tree[0]) is not str or
            tree[0] not in ARITY or len(tree) != 1 + ARITY[tree[0]]):
        raise ValueError("Invalid operation, variable or literal")
    return 1 + sum(_size(t, variables, depth+1) for t in tree[1:])


def validate(program):
    if type(program) is not dict or set(program) != set(FIELDS):
        raise ValueError("Expected edit, trial and keep")
    for name in FIELDS:
        if _size(program[name], FIELDS[name], 1) > MAX_NODES:
            raise ValueError("Expression too large")
    return program


def parse(raw):
    if type(raw) is not str or len(raw) > 8000:
        raise ValueError("Invalid response")
    msg = json.loads(raw, object_pairs_hook=unique)
    if (type(msg) is not dict or set(msg) != {"hypothesis", "rationale", "falsifier", "program"}
            or any(type(x) is not str or not x.strip() for x in msg.values())):
        raise ValueError("Invalid research record")
    return validate(json.loads(msg["program"], object_pairs_hook=unique))


def _eval(tree, env):
    if type(tree) is str:
        return env[tree]
    if type(tree) is not list:
        return float(tree)
    op = tree[0]
    x = [_eval(t, env) for t in tree[1:]]
    if op == "div":
        valid = np.abs(x[1]) >= 1e-9
        result = np.where(valid, x[0]/np.where(valid, x[1], 1.), 0.)
    elif op == "pos":
        result = np.where(x[0] > 0, x[1], x[2])
    else:
        result = {"add": np.add, "sub": np.subtract, "mul": np.multiply, "abs": np.abs,
                  "neg": np.negative, "min": np.minimum, "max": np.maximum}[op](*x)
    return np.clip(result, -LIMIT, LIMIT)


def _check(stats, periods):
    if (not isinstance(stats, np.ndarray) or stats.dtype != np.int64 or stats.ndim < 3
            or stats.shape[-3:] != (periods, 3, 2) or not stats.size
            or np.any(stats < -SCALE) or np.any(stats > SCALE) or np.any(stats[..., 1] < 0)):
        raise ValueError("Expected bounded linear and quadratic terms")


def context(history):
    """Two halves of F. Last dimensions are period, stratum and (linear, quadratic)."""
    _check(history, 2)
    pooled = history.sum(axis=-3)
    whole = pooled.sum(axis=-2, keepdims=True)
    def optimal(pair):
        lin, quad = pair[..., 0], pair[..., 1]
        return np.clip(np.divide(lin, 2*quad, out=np.zeros_like(lin, dtype=float),
                                 where=quad > 0), -2., 2.)
    # Each half is already an article mean. Combine with equal weights.
    return dict(d=optimal(pooled), m=optimal(whole),
                n=pooled[..., 1] * (500/SCALE), N=whole[..., 1] * (500/SCALE),
                u=optimal(history[..., 0, :, :]), v=optimal(history[..., 1, :, :]),
                k=np.arange(3, dtype=float))


def edit(program, history):
    env = context(history)
    raw = _eval(validate(program)["edit"], env)
    delta = np.broadcast_to(raw, env["d"].shape)
    # The bound keeps p + delta*p*(1-p) within [0,1].
    return np.where(env["n"] > 0, np.rint(np.clip(delta, -1., 1.)*10000), 0).astype(np.int64)


def improvements(delta, observations):
    """Per-period parent Brier loss minus edited loss in billionths.

    Compute with bounded integer intermediates. Round once after summing three
    strata, with half units away from zero. Observations encode the mean of
    (2*p*(1-p)*(y-p), (p*(1-p))**2) over titles with per-title heading means.
    """
    _check(observations, 6)
    if (not isinstance(delta, np.ndarray) or delta.dtype != np.int64 or
            delta.shape != observations.shape[:-3]+(3,) or
            np.any(delta < -10000) or np.any(delta > 10000)):
        raise ValueError("Bad calibration edit")
    x = delta[..., None, :]
    linear = observations[..., 0]*x*10000
    quad = observations[..., 1]*x*x
    value = (linear-quad).sum(axis=-1)
    return np.sign(value)*((np.abs(value)+50_000_000)//100_000_000)


def _signal(pair):
    if (not isinstance(pair, np.ndarray) or pair.dtype != np.int64 or pair.ndim < 1 or
            pair.shape[-1] != 2 or not pair.size or np.any(pair < -10*SCALE) or
            np.any(pair > 10*SCALE)):
        raise ValueError("Need paired, signed gains")
    left, right = pair[..., 0], pair[..., 1]
    return (left+right)/200000., np.abs(left-right)/200000.


def admit(program, early):
    a, s = _signal(early)
    return np.broadcast_to(_eval(validate(program)["trial"], dict(a=a, s=s)) > 0, a.shape)


def retain(program, early, trial):
    a, s = _signal(early)
    b, t = _signal(trial)
    if a.shape != b.shape:
        raise ValueError("Unmatched periods")
    return np.broadcast_to(_eval(validate(program)["keep"], dict(a=a, s=s, b=b, t=t)) > 0, a.shape)


def decide(program, early, trial):
    entry = admit(program, early)
    stay = retain(program, early, trial)
    return np.asarray(entry.astype(np.int64) + (entry & stay), dtype=np.int64)


def utility(gain, choice):
    if (not isinstance(gain, np.ndarray) or gain.dtype != np.int64 or gain.ndim < 1
            or gain.shape[-1] != 6 or not gain.size or np.any(gain < -10*SCALE)
            or np.any(gain > 10*SCALE) or not isinstance(choice, np.ndarray)
            or choice.dtype != np.int64 or choice.shape != gain.shape[:-1]
            or np.any(choice < 0) or np.any(choice > 2)):
        raise ValueError("Unmatched gains and choices")
    return gain[..., 2:4].sum(axis=-1)*(choice > 0) + gain[..., 4:6].sum(axis=-1)*(choice == 2)


def apply(program, tasks, *, judge=None):
    """F1 F2 A1 A2 B1 B2 C1 C2. C is used only in the return calculation."""
    _check(tasks, 8)
    delta = edit(program, tasks[..., :2, :, :])
    gain = improvements(delta, tasks[..., 2:, :, :])
    choice = decide(program if judge is None else judge, gain[..., :2], gain[..., 2:4])
    return delta, gain, choice, utility(gain, choice)
