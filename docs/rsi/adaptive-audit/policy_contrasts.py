"""Prospective paired contrasts for learning, governance, acquisition and retrieval."""
from collections import Counter
from dataclasses import dataclass

import numpy as np

from rank_data import need, p

SCALE = 12 * p.DEN * 5
GROUPS = ("matched", "rotated", "withheld")
SEED = 307_294
DRAWS = 50_000
WIDTH = 34


@dataclass(frozen=True, slots=True)
class Contrast:
    name: str
    group: str
    terms: tuple
    minimum: int = 0  # thousandths

    def raw(self, values):
        v = sum(w*values[h, m, g].astype(np.int64) for w, h, m, g in self.terms)
        need(v.ndim == 2 and v.shape[0] == 12 and 2 <= v.shape[1] <= 384)
        need(np.abs(v).max() <= SCALE*4)
        return v


def diff(left, right):
    return left + tuple((-w, h, key, g) for w, h, key, g in right)


def key(label, g=5, arm=GROUPS[0]):
    return ((1, arm, label, g),)


def benefit(g, arm=GROUPS[0]):
    return diff(key("judge", g, arm), key("judge_empty", g, arm))


def delta(fn, arm):
    return diff(fn(5, arm), fn(1, arm))


def design():
    out = []

    def add(group, name, a, b, minimum=0):
        out.append(Contrast(name, group, diff(a, b), minimum))

    # RQ3. The same numerical program occupies G1 in each arm of a block.
    matched = GROUPS[0]
    def judge(g, h):
        return key("judge", g, h)

    add("learning", "judgment_change", key("judge"), key("judge", 1), 5)
    add("learning", "benefit_change", benefit(5), benefit(1), 5)
    add("learning", "delayed_value", key("judge"), key("judge_empty"))
    add("learning", "delayed_alignment", key("judge"), key("judge_shift"))
    for other in GROUPS[1:]:
        add("learning", "benefit_vs_"+other, delta(benefit, matched), delta(benefit, other))
        add("learning", "judgment_vs_"+other, delta(judge, matched), delta(judge, other))
    for g in range(2, 6):
        add("learning", "benefit_step_"+str(g), benefit(g), benefit(g-1))

    # RQ4. All submissions remain in assignment order under each intervention.
    add("authority", "active_change", key("native"), key("native", 0), 5)
    for target in ("accept", "prior", "audit", "start", "no_return", "shift", "empty"):
        add("authority", "active_vs_"+target, key("native"), key("native_"+target))
    for arm in GROUPS[1:]:
        add("authority", "active_vs_"+arm, key("native"), key("native", 5, arm))
    for target in ("prior", "audit"):
        add("authority", "judge_vs_"+target, key("judge"), key("judge_"+target))

    add("acquisition", "fewer_flat_audits", key("flat_first"), key("flat"))
    for label in ("judge", "native"):
        for target in ("first", "fixed"):
            add("acquisition", label+"_vs_"+target, key(label), key(label+"_"+target))
    for target in ("bm25", "character", "cosine", "stem", "ridge"):
        add("retrieval", "active_vs_"+target, key("native"), key(target))

    need(len(out) == WIDTH == len({v.name for v in out}))
    need(Counter(v.group for v in out) == dict(learning=12, authority=12, acquisition=5, retrieval=5))
    return tuple(out)


def paired(values):
    for arm in GROUPS[1:]:
        for outcome in ("judge", "judge_empty", "native", "draft"):
            need(np.array_equal(values[GROUPS[0], outcome, 1], values[arm, outcome, 1]))
    keys = {v[1:] for term in design() for v in term.terms}
    n = values[GROUPS[0], "native", 0].shape[1]
    for k in keys:
        raw = values[k]
        need(raw.shape == (12, n) and raw.dtype == np.int64)
        need(0 <= raw.min() <= raw.max() <= SCALE)
    return np.stack([item.raw(values) for item in design()])


def weights(rng, n, rows):
    picks = rng.integers(n, size=(rows, n), dtype=np.int64)
    key = picks + n*np.arange(rows)[:, None]
    return np.bincount(key.ravel(), minlength=rows*n).reshape(rows, n)


def distributions(a, draws=DRAWS, seed=SEED):
    """Exact integer sums below 2**53, including all pairings during resampling."""
    k, m, n = a.shape
    need(k == WIDTH and m == 12 and 2 <= n <= 384 and a.dtype == np.int64)
    need(np.max(np.abs(a)) <= 4*SCALE)
    need(4*SCALE*m*n < 2**53)
    block = np.random.Generator(np.random.PCG64(seed))
    journal = np.random.Generator(np.random.PCG64(seed+1))
    y = np.empty((3, k, draws), dtype=np.int64)
    b_totals = a.sum(axis=2)
    j_totals = a.sum(axis=1)
    all_values = a.reshape(k, m*n).astype(np.float64)
    for left in range(0, draws, 256):
        end = min(draws, left+256)
        b = weights(block, m, end-left)
        j = weights(journal, n, end-left)
        products = (b[:, :, None]*j[:, None, :]).reshape(end-left, m*n)
        y[0, :, left:end] = b_totals @ b.T
        y[1, :, left:end] = j_totals @ j.T
        y[2, :, left:end] = all_values @ products.astype(np.float64).T
    return y


def describe(a, sims):
    count, blocks, n = a.shape
    need(a.dtype == np.int64 and sims.dtype == np.int64 and sims.shape == (3, count, DRAWS))
    ordered = np.sort(sims, axis=-1)
    offset = DRAWS//(20*WIDTH)
    lo = DRAWS//40
    out = []
    for pos, term in enumerate(design()):
        row = a[pos]
        gross = int(row.sum())
        margins = {label: [int(ordered[z, pos, i]) for i in (lo, DRAWS-1-lo, offset)]
                   for z, label in enumerate(("writers", "journals", "joint"))}
        minus = [gross-int(row.sum(axis=v).max()) for v in (1, 0)]
        directed = min(bounds[-1] for bounds in margins.values()) > 0 and min(minus) > 0
        minimum = not term.minimum or gross*1000 >= term.minimum*blocks*n*SCALE
        out.append(dict(effect=term.name, group=term.group, numerator=gross,
                        denominator=blocks*n*SCALE, intervals=margins,
                        omitted_worst=minus, directional=directed, threshold=term.minimum,
                        magnitude=minimum, passes=directed and minimum))
    criteria = {group: all(q["passes"] for q in out if q["group"] == group)
                for group in ("learning", "authority", "acquisition", "retrieval")}
    return dict(blocks=blocks, journals=n, draws=DRAWS, seed=SEED, comparisons=WIDTH,
                lower_index=offset, bounds=[lo, DRAWS-1-lo], effects=out, criteria=criteria,
                all_groups=all(criteria.values()))
