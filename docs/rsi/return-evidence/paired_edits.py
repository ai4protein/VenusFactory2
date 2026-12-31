"""Replay the unseen indexing decisions twice and check every linear bound."""
from archive_client import need, pack
from prior_pool import EARLIER
import edit_choices as first
import read_choices as second
import decision_quality as quality
import read_quality as other
import edit_contrasts as terms
import edit_statistics as stats
import read_statistics as reader
import numpy as np

NAMES = terms.ARMS
POSITIONS = 80
BLOCKS = tuple(range(12))
need(NAMES == second.NAMES and terms.UNIT == POSITIONS)
need(len(terms.LINEAR) == 51 and len(terms.TESTS) == 60)


class Replays:
    def __init__(self, fitting, controls, specification, common, assignments):
        self.blocks = first.blocks(common, assignments)
        self.scorer = first.Evaluation(fitting, controls)
        rows = [(z.document.vectors, z.mask) for z in fitting]
        self.other = second.Checker(specification, assignments, rows)
        need(len(self.blocks) == 12 and len(rows) == 30)
        need([list(z.weights) for z in controls] == specification["weights"])

    def run(self, support, article):
        """Only marked support and an unmarked second document can enter."""
        records = []
        for index, block in enumerate(self.blocks):
            paths = self.scorer.evaluate(block, support, article)
            copy = self.other.read(index, support.document.vectors, support.mask, article.vectors)
            need(pack(paths) == pack(copy), "different choice, menu, state, action, or offer")
            need(pack(first.paths(paths)) == pack(second.extract(copy)), "different picks")
            records.append(paths)
        return records


def extremes(records):
    """Evaluate each possible single hit jointly across all blocks. No target mask."""
    need(len(records) == 12)
    zero = np.zeros(POSITIONS, dtype="int64")
    totals = {name: {k: zero.copy() for k in terms.DIRECT + terms.BASELINES + terms.ERRORS}
              for name in NAMES}
    weights = {}
    for item in records:
        for name, paths in second.extract(item).items():
            for metric, choices in paths.items():
                need(len(choices) in (1, 5))
                for x in choices:
                    if x not in weights:
                        raw = np.frombuffer(x.to_bytes(10, "little"), dtype=np.uint8)
                        weights[x] = np.unpackbits(raw, bitorder="little").astype("int64")
                        need(sum(weights[x]) == 16)
                    totals[name][metric] += (5 // len(choices)) * weights[x]
    for row in totals.values():
        for k in ("1", "2"):
            row["L" + k] = row["J" + k] - row["Z" + k]
    # The nine nonlinear entries are explicitly excluded. Their placeholders
    # cannot contribute to a bound on any of the other 51 effects.
    outcomes = np.stack(other.test_values(totals))
    need(outcomes.shape == (60, 80))
    need(not np.any(outcomes[36:45]))
    linear = np.concatenate((outcomes[:36], outcomes[45:]))
    need(not np.any(linear.sum(axis=1)))
    upper = np.maximum(0, linear).sum(axis=1).tolist()
    prev = terms.bounds([first.paths(item) for item in records])
    need([prev[t.description] for t in terms.LINEAR] == [(-v, v) for v in upper])
    return upper


def graded(record, match):
    """Call only after a decision seal. Check all raw measures and all differences."""
    result = quality.score(record, match)
    recounted = other.tally(record, match)
    need(recounted == result["values"])
    need(other.test_values(recounted) == result["contrasts"])
    return result


def infer(panel, differences):
    observed = stats.analyze(panel, differences)
    audit = reader.verify(observed, differences, panel.groups, panel.omit, panel.endpoint)
    return observed, audit


def bounds(panel, per_pair):
    raw = np.asarray([per_pair], dtype=np.int64)
    need(raw.shape == (1, len(panel.groups), len(terms.LINEAR)))
    totals, size = panel.means(raw)
    restricted, den = panel.means(raw, True)
    return {t.description: dict(
                low=stats.rational(-v, size * 12), high=stats.rational(v, size * 12),
                reduced_high=stats.rational(z, den * 12), changed_pairs=int(np.sum(raw[0, :, k] > 0)),
                meets_minimum=bool(v > 0 and (not t.minimum or 200 * int(v) >= size * 12)))
            for k, (t, v, z) in enumerate(zip(terms.LINEAR, totals, restricted, strict=True))}


def within(contrasts, upper):
    need(len(contrasts) == 12 and len(upper) == 51)
    cap = iter(upper)
    for k, t in enumerate(terms.TESTS):
        if t.group != "errors":
            need(abs(sum(r[k] for r in contrasts)) <= next(cap))
    need(next(cap, None) is None)
