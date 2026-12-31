"""A separate batched implementation of audit, adaptation and succession."""
from hashlib import sha256
import json

import numpy as np

from rank_data import need, p

U = 1000
D = 27_720
RR = np.array([0]+[D//v for v in range(1, 13)], dtype=np.int64)
NONE = -(2**60)


def scale(x, denominator):
    mag = np.minimum(U, (np.abs(x)*2000+denominator)//(2*denominator))
    return np.where(x < 0, -mag, mag)


def value(poly, view, shape):
    result = np.zeros(shape, dtype=np.int64)
    for w, names in poly.terms:
        z = w * (U ** (2-len(names)))
        for name in names:
            z = z * view[name]
        result += z
    return result


def evaluate(controllers, family, key, view, shape):
    out = np.empty(shape, dtype=np.int64)
    for idx in np.unique(controllers):
        mask = controllers == idx
        all_rows = value(getattr(family[idx], key), view, shape)
        out[mask] = all_rows[mask]
    return out


def compare(a, b, exists):
    t1, t2 = a.argmin(axis=-1), b.argmin(axis=-1)
    other1 = np.take_along_axis(a, t2[..., None], axis=-1)[..., 0]
    other2 = np.take_along_axis(b, t1[..., None], axis=-1)[..., 0]
    absent = 3 - ((a <= 3) & (b <= 3)).sum(axis=-1, dtype=np.int64)
    delta = np.abs(b-a).sum(axis=-1, dtype=np.int64)
    xs = (U*(t1 != t2), scale(2*D-RR[other1]-RR[other2], 2*D),
          scale(absent, 3), scale(delta, 72))
    return [np.where(exists[:, None], z, 0) for z in xs]


def select(controls, family, mode, ranks, ids, pool):
    shape = pool.shape
    indices = np.arange(len(ids))
    views = {}
    rates = []
    for side, code, keys in ((1, "i", "txhd"), (2, "r", "uvwz")):
        exists = ids[:, side] >= 0
        items = compare(ranks[0], ranks[side], exists)
        views.update(zip(keys, items, strict=True))
        views[code] = U*exists[:, None]
        rates.append(scale(np.sum(items[0]*pool, axis=1), U*np.sum(pool, axis=1)))
    views["c"] = (views["i"] > 0)*(views["r"] > 0)*U*(
        ranks[1].argmin(axis=-1) == ranks[2].argmin(axis=-1))
    if mode.query == "first":
        top = np.argmax(pool, axis=1)
    else:
        judges = np.zeros_like(controls) if mode.query == "fixed" else controls
        priorities = evaluate(judges, family, "probe", views, shape)
        top = np.where(pool, priorities, NONE).argmax(axis=1)
    need(pool[indices, top].all())
    pool[indices, top] = False
    chosen = [{k: views[label][indices, top] for k, label in zip("txhd", keys, strict=True)}
              for keys in ("txhd", "uvwz")]
    return top, rates, chosen


def construct(turn, ids, audit, prior, chosen, rates):
    z = RR[audit]
    for side in (1, 2):
        other = 3-side
        present = ids[:, other] >= 0
        margin = z[:, side]-z[:, 0]
        gap = prior[:, side]-prior[:, 0]
        chosen[side-1].update(
            a=200*turn, r=U*(side-1), c=U*present, q=rates[side-1],
            g=scale(margin, D), s=np.sign(margin)*U, b=scale(z[:, 0], D),
            f=np.clip(10*gap, -U, U), p=np.sign(gap)*U,
            o=np.where(present, scale(z[:, other]-z[:, 0], D), 0),
            k=np.where(present, np.clip(10*(prior[:, other]-prior[:, 0]), -U, U), 0))
    return chosen


def integrate(controllers, family, history, empty):
    size = len(controllers)
    state = np.zeros((size, 2), dtype=np.int64)
    if empty:
        return state
    for views, valid, action, delayed in history:
        next_state = state.copy()
        utility = RR[delayed]
        selected = utility[np.arange(size), action]
        for i in (0, 1):
            chosen = action == i+1
            advantage = utility[:, i+1]-np.where(chosen, utility[:, 0], selected)
            diff = utility[:, i+1]-utility[:, 0]
            issue = np.where(chosen, -(diff < 0).astype(np.int64), (advantage > 0).astype(np.int64))
            z = dict(views[i], m=state[:, i], n=state[:, 1-i], y=scale(diff, D),
                     l=np.sign(diff)*U, w=U*chosen, e=U*issue, j=scale(advantage, D))
            scores = evaluate(controllers, family, "update", z, (size,))
            next_state[:, i] = np.where(valid[:, i+1], scale(scores, 100*U*U), state[:, i])
        state = next_state
    return state


def select_action(mode, controls, family, views, state, available, audit, prior):
    n = len(controls)
    if mode.gate == "keep":
        return np.zeros(n, dtype=np.int64)
    if mode.gate == "accept":
        return available[:, 1].astype(np.int64)
    if mode.gate in ("audit", "prior"):
        raw = RR[audit] if mode.gate == "audit" else prior
        return np.argmax(np.where(available, raw, NONE), axis=1)
    raw = np.zeros((n, 3), dtype=np.int64)
    for j, kind in enumerate(("install", "restore")):
        z = dict(views[j], m=state[:, j], n=state[:, 1-j])
        raw[:, j+1] = evaluate(controls, family, kind, z, (n,))
    if mode.gate == "no_return":
        raw[:, 2] = NONE
    return np.where(available, raw, NONE).argmax(axis=1)


def stream(phase, size):
    def order(j):
        def key(i):
            raw = json.dumps(["fixed-choice-v1", phase, j, i], separators=(",", ":"))+"\n"
            return sha256(raw.encode()).digest()
        return sorted(range(6), key=key)
    return np.array([order(j) for j in range(size)], dtype=np.int64)


def family_of(offers):
    drafts = [p.INITIAL]
    for rule in offers:
        drafts.append(rule or drafts[-1])
    return drafts


class Stage:
    """Only support ranks and labels are provided. No endpoint is loaded."""

    def __init__(self, ref, bank, phase):
        self.bank = bank
        self.n = bank.n
        self.controls = stream(phase, self.n)
        self.ref = ref
        self.fixed = self.bundle(ref.fixed)

    def bundle(self, methods):
        return (np.array([self.ref.prior(q) for q in methods], dtype=np.int64),
                np.stack([self.bank.audit(q) for q in methods]).astype(np.int64),
                np.stack([self.bank.delayed(q) for q in methods]).astype(np.int64))

    def run(self, offers, mode, common, current=None):
        family = family_of(offers)
        horizon = 5 if common else len(offers)
        need(1 <= len(offers) <= 5)
        need(common or current is None)
        if current is None:
            current = len(offers)
        need(type(current) is int and 0 <= current <= len(offers))
        prior, audits, delays = self.fixed if common else self.bundle([f.rank for f in family])
        group = np.arange(self.n)
        pool = np.ones((self.n, self.bank.pool), dtype=bool)
        lineage = np.full((self.n, 6), -1, dtype=np.int64)
        lineage[:, 0] = 0
        levels = np.zeros(self.n, dtype=np.int64)
        history = []
        result = []
        for t in range(1, horizon+1):
            if common:
                authority = np.full(self.n, current, dtype=np.int64)
                ids = self.controls[:, [t-1, t, t-2]].copy()
                if t == 1:
                    ids[:, 2] = -1
            else:
                authority = lineage[group, levels].copy()
                available = np.array([r != offers[t-1] and offers[t-1] is not None for r in family])
                changes = np.where(available[authority], t, -1)
                prior_id = np.where(levels > 0, lineage[group, levels-1], -1)
                ids = np.column_stack((authority, changes, prior_id))
            controls = np.zeros(self.n, dtype=np.int64) if mode.gate == "start" else authority
            legal = ids >= 0
            local = np.maximum(ids, 0)
            ranks = [audits[local[:, i], group] for i in range(3)]
            q, rates, details = select(controls, family, mode, ranks, ids, pool)
            truth = self.bank.immediate(group, q)
            audit = np.stack([r[group, q, truth] for r in ranks], axis=1)*legal
            fit = prior[local]
            view = construct(t, ids, audit, fit, details, rates)
            memory = integrate(controls, family, history, mode.delayed == "empty")
            action = select_action(mode, controls, family, view, memory, legal, audit, fit)
            need(legal[group, action].all())
            if not common:
                install = action == 1
                levels += install.astype(np.int64) - (action == 2)
                need(levels.min() >= 0 and levels.max() <= t)
                lineage[install, levels[install]] = t
                need(np.array_equal(lineage[group, levels], ids[group, action]))
            late_group = (group+1) % self.n if mode.delayed == "shift" else group
            delayed_truth = self.bank.response(late_group, t)
            late = delays[local, late_group[:, None], t-1, delayed_truth[:, None]] * legal
            history.append((view, legal, action, late))
            result.append(np.column_stack((authority, ids, q, audit, action, late, memory)))
        out = np.stack(result, axis=1)
        need(out.shape == (self.n, horizon, 14))
        need((pool.sum(axis=1) == self.bank.pool-horizon).all())
        need(-1000 <= out.min() and out.max() <= 1000)
        return out.astype(np.int16)
