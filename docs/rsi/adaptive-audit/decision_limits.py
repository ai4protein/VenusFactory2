"""Upper limits on the differences that recorded choices can produce."""
from math import comb, gcd
import sys

from numpy.random import Generator, PCG64

import decision_flow as flow
import policy_contrasts as criteria
from rank_data import FIXED, ROOT, digest, need, np, p, pack
from transport import write

a = flow.a
t = flow.tracks
FILE = ROOT/"limits.lock"
CODE = tuple(ROOT/f for f in ("SUPPORT_LIMITS.md", "decision_limits.py", "check_limits.py",
                              "test_decision_limits.py", "test_check_limits.py"))
FLAT = "fewer_flat_audits"
DEN = 60
FACTOR = 27720
need(criteria.SCALE == DEN*FACTOR)


def primitive(poly):
    need(poly.field == "rank")
    divisor = gcd(*(c for c, _ in poly.terms))
    need(divisor > 0)
    return tuple((c//divisor, name) for c, name in poly.terms)


def upper(counts):
    need(counts.dtype == np.int64 and np.all(counts.sum(axis=-1) == 0))
    return 11*np.maximum(counts, 0).sum(axis=-1)


def missed_writers(size=12, draws=50000):
    """For each candidate set of positive writers count draws missing the entire set."""
    need(size in range(1, 13) and 0 < draws <= 50000)
    rng = Generator(PCG64(307294))
    order = rng.integers(size, size=(draws, size), dtype=np.int64)
    codes = np.bitwise_or.reduce(1 << order, axis=1)
    # A set is missed precisely when the sampled set is a subset of its complement.
    totals = np.bincount(codes, minlength=1 << size)
    for bit in range(size):
        step = 1 << bit
        pairs = totals.reshape(-1, 2*step)
        pairs[:, step:] += pairs[:, :step]
    return totals[::-1].copy()


def resolution():
    missing = missed_writers()
    result = []
    for k in range(13):
        group = [int(n) for i, n in enumerate(missing) if i.bit_count() == k]
        need(len(group) == comb(12, k))
        result.append(dict(positive=k, subsets=len(group), minimum=min(group), maximum=max(group),
                           excluded=sum(v >= 74 for v in group)))
    need(sum(x["subsets"] for x in result) == 4096)
    return result


def identifiers(rules):
    labels = {}
    mapping = {}
    for key, methods in rules.items():
        need(len(methods) == 6)
        mapping[key] = np.array([labels.setdefault(primitive(r), len(labels))
                                 for r in methods], dtype=np.int64)
    return len(labels), mapping


def winner(trace):
    menu = trace[..., 1:4]
    indices = trace[..., 8]
    need(np.all((0 <= indices) & (indices < 3)))
    out = np.take_along_axis(menu, indices[..., None], axis=-1)[..., 0]
    need(np.all((out >= 0) & (out < 6)))
    return out


def vectors(count, indices):
    need(indices.dtype == np.int64 and indices.ndim == 2 and indices.shape[1] in (1, 5))
    need(np.all((0 <= indices) & (indices < count)))
    result = np.zeros((indices.shape[0], count), dtype=np.int64)
    np.add.at(result, (np.arange(len(indices))[:, None], indices), 5//indices.shape[1])
    need(np.all(result.sum(axis=1) == 5))
    return result


class History:
    def __init__(self, rules, numbers, count, n, block, data):
        self.n, self.count, self.maps = n, count, numbers
        self.paths = dict(zip(t.KEYS, data, strict=True))
        self.fixed = numbers["fixed"]
        self.by_arm = {h: numbers[block, h] for h in criteria.GROUPS}
        need(all(rules[block, h][0] == rules["fixed"][0] for h in self.by_arm))
        self.done = {}

    def make(self, h, key, generation):
        if key in FIXED:
            idx = self.fixed[FIXED.index(key)]
            return vectors(self.count, np.full((self.n, 1), idx, np.int64))
        if key in ("flat", "flat_first"):
            mode = "first" if key == "flat_first" else "aligned"
            trace = self.paths[h, "judge", generation, mode]
            positions = trace[..., 5:8]
            need(np.all(positions[..., 0] > 0))
            equal = np.all((positions == 0) | (positions == positions[..., 0:1]), axis=2)
            return 12*equal.sum(axis=1, dtype=np.int64)
        category, _, option = key.partition("_")
        mode = option or "aligned"
        if category == "judge":
            return vectors(self.count, self.fixed[winner(self.paths[h, category, generation, mode])])
        need(category == "native" and generation in range(6))
        if generation:
            selected = winner(self.paths[h, category, 5, mode])[:, generation-1:generation]
        else:
            selected = np.zeros((self.n, 1), dtype=np.int64)
        return vectors(self.count, self.by_arm[h][selected])

    def value(self, entry):
        if entry not in self.done:
            self.done[entry] = self.make(*entry)
        return self.done[entry]

    def evaluate(self, term):
        return sum(w*self.value((h, key, g)) for w, h, key, g in term.terms)


def measure(choices, reference, n, blocks):
    rules = {"fixed": reference.fixed}
    for k, offers in choices.items():
        rules[k] = tuple(r.rank for r in t.slow.programs(offers))
    size, indices = identifiers(rules)
    design = criteria.design()
    u = np.empty((len(design), 12, n), dtype=np.int64)
    summed = {term.name: np.zeros((n, size), dtype=np.int64)
              for term in design if term.name != FLAT}
    for b, data in zip(range(12), blocks, strict=True):
        history = History(rules, indices, size, n, b, data)
        for k, term in enumerate(design):
            piece = history.evaluate(term)
            if term.name == FLAT:
                u[k, b] = piece
            else:
                summed[term.name] += piece
                u[k, b] = upper(piece)
    pooled = np.stack([u[k].sum(axis=0) if term.name == FLAT else upper(summed[term.name])
                       for k, term in enumerate(design)])
    need(np.all(pooled <= u.sum(axis=1)) and np.abs(u).max() <= 4*DEN)
    return u, pooled, size


def marginal(pooled):
    """Only journal-only resampling preserves the original writer sum."""
    n = pooled.shape[-1]
    rng = Generator(PCG64(307295))
    possible = np.empty((len(pooled), criteria.DRAWS), dtype=np.int64)
    for start in range(0, criteria.DRAWS, 200):
        total = min(200, criteria.DRAWS-start)
        ids = rng.integers(n, size=(total, n), dtype=np.int64)
        possible[:, start:start+total] = pooled[:, ids].sum(axis=2)*FACTOR
    return np.sort(possible, axis=1)


def remnant(totals):
    return int(totals.sum()-totals.max())


def envelope(u, pooled):
    x = u*FACTOR
    report = criteria.describe(x, criteria.distributions(x))
    journal = marginal(pooled)
    need(report["draws"] == 50000 and report["lower_index"] == 73)
    rows = []
    for k, (term, effect) in enumerate(zip(criteria.design(), report["effects"], strict=True)):
        j = pooled[k]*FACTOR
        total, remainder = int(j.sum()), remnant(j)
        q = [int(journal[k, i]) for i in (1250, 48749, 73)]
        need(effect["effect"] == term.name and total <= effect["numerator"])
        need(all(x <= y for x, y in zip(q, effect["intervals"]["journals"], strict=True)))
        need(remainder <= effect["omitted_worst"][1])
        threshold = not term.minimum or 1000*total >= term.minimum*effect["denominator"]
        allowed = effect["passes"] and remainder > 0 and q[-1] > 0 and threshold
        if term.name == FLAT:
            need(allowed == effect["passes"])
        else:
            need(np.all(j >= 0))
        rows.append(dict(effect=term.name, journal_total=total, omit_journal=remainder,
                         journal_intervals=q, magnitude_possible=threshold,
                         permits_pass=allowed,
                         nonzero_cells=int(np.count_nonzero(u[k])),
                         nonzero_writers=int(np.any(u[k] != 0, axis=1).sum()),
                         nonzero_journals=int(np.count_nonzero(j))))
    return rows, report


def derive(key):
    versions = flow.chain(a.VERIFIED, key)
    flow.verified_tracks(versions)
    authors = flow.verify_authors()
    choices = t.programs(authors)
    ref = flow.Reference(flow.q.stage("fit"))
    need(ref.export() == authors["fixed"])
    locked = versions[a.VERIFIED]["confirm"]
    n, pool = locked["count"], locked["pool"]
    blocks = (t.decode(a.read(path), a.fp(a.DECIDE), b, n, pool)
              for b, path in enumerate(t.TRACKS))
    limits, pooled, functions = measure(choices, ref, n, blocks)
    summary, optimistic = envelope(limits, pooled)
    return dict(verified=key, journals=n, blocks=12, scale=DEN, rankers=functions,
                code=a.fixed(CODE), support=resolution(), summary=summary, optimistic=optimistic,
                by_cell=limits.tolist(), by_journal=pooled.tolist())


def run(args):
    need(len(args) == 2 and args[0] in ("--write", "--verify") and a.hexadecimal(args[1]))
    create = args[0] == "--write"
    inputs = [*flow.base_files(), *flow.SEQUENCE[:-1], *a.phases("support"), *t.TRACKS, *CODE]
    if create:
        a.clear((FILE, a.OPEN, a.FINAL, *a.phases("endpoint")))
    else:
        inputs.append(FILE)
    sys.addaudithook(a.guard(inputs, [FILE] if create else ()))
    flow.examine([a.FINAL, a.OPEN, *a.phases("endpoint"), flow.log.LOG,
                  ROOT/"estimates.json", ROOT/"cell_00.csv", a.SHARDS/"questions_endpoint_00.json"])
    key = args[1] if create else a.read(FILE, args[1])["verified"]
    answer = derive(key)
    need(len(pack(answer)) < 2_000_000)
    if create:
        write(FILE, answer)
    need(pack(answer) == FILE.read_bytes())
    print(args[0], len(answer["summary"]), "contrasts", a.fp(FILE))


if __name__ == "__main__":
    run(sys.argv[1:])
