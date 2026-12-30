"""Known synthetic gains, a scalar resampler and no terminal observations."""

from copy import deepcopy
from fractions import Fraction as Q
from random import Random
import unittest

import scale_effects as e
from experience import ARMS
from transport import pack

DEN = e.c.DEN


def subject():
    def zero():
        return [0] * 5

    rows = {a: {name: zero() for name in e.c.TARGET} for a in ARMS}
    matched = rows["matched"]
    matched.update({k: zero() for k in e.c.PATHS})
    matched["selectors"] = dict.fromkeys(e.c.CHECKS, 0)
    return rows


def decisions():
    return {s: dict(actor=3, native=0, forced={r: [0, 0] for r in ARMS}) for s in ARMS}


def weights(v, q):
    p = (len(v) - 1) * q
    lo = int(p)
    vals = sorted(v)
    return vals[lo] + (p - lo) * (vals[min(len(v) - 1, lo + 1)] - vals[lo])


def scalar(matrix, n):
    rng = Random(729053)
    samples = [[], [], []]
    for _ in range(n):
        rows = [rng.randrange(8) for _ in range(8)]
        cols = [rng.randrange(len(matrix[0])) for _ in matrix[0]]
        for vals, ix, jx in zip(
            samples, (range(8), rows, rows), (cols, range(len(matrix[0])), cols), strict=True
        ):
            vals.append(sum(matrix[i][j] for i in ix for j in jx))
    return samples


class TestEffects(unittest.TestCase):
    def test_tail_uses_57_even_for_53(self):
        xs = list(range(1141))
        value = e.intervals(xs, 7)
        self.assertEqual(Q(*value["adjusted"]), Q(1, 7))
        self.assertNotEqual(value, e.c.bound(xs, 7))
        self.assertEqual(e.CUTOFF, Q(1, 20 * 57))
        self.assertEqual(e.c.REPLICATES, 50_000)
        self.assertEqual(e.c.RANDOM_SEED, 729053)

    def test_paired_reviewer_and_conditional_authority(self):
        case = decisions()
        for source, w in zip(ARMS, (4, 2, 1), strict=True):
            case[source]["forced"] = {"matched": [1, w], "reassigned": [1, 0], "absent": [4, w]}
        self.assertEqual(tuple(e.handoff(case).values()), (4, 7, 9, 0))
        case["matched"].update(actor=4, native=4)
        self.assertEqual(tuple(e.handoff(case).values()), (4, 7, 9, 9))
        case["matched"]["native"] = 3
        with self.assertRaises(ValueError):
            e.handoff(case)
        with self.assertRaises(ValueError):
            e.handoff({"matched": case["matched"]})
        altered = decisions()
        altered["absent"]["forced"]["matched"][0] = DEN + 1
        with self.assertRaises(ValueError):
            e.handoff(altered)

    def test_inference_conditional_on_authorization(self):
        primary = e.contrasts(subject(), None)
        all_points = e.contrasts(subject(), decisions())
        self.assertEqual((len(primary), len(all_points)), (53, 57))
        for row, g in ((primary, 4), (all_points, 5)):
            table = [[dict(row) for j in range(4)] for i in range(8)]
            results = e.summarize(table, g, 6)
            self.assertEqual(results["estimable"], len(row))
            self.assertEqual(results["family"], 57)
            self.assertEqual(results["alpha"], [1, 1140])
            self.assertTrue(all(not s["passes"] for s in results["effects"].values()))
            self.assertIs(results["decision"]["joint"], None if g == 4 else False)
            with self.assertRaises(ValueError):
                e.summarize(table, 9 - g, 6)
            with self.assertRaises(ValueError):
                e.estimate(table, g)

    def test_exact_resampling_against_scalar_enumeration(self):
        grid = [[i * 1000 - j * j * 101 - 2640 for j in range(5)] for i in range(8)]
        rows = []
        for values in grid:
            batch = []
            for val in values:
                obs = subject()
                obs["matched"]["adapted"][4] = max(0, val)
                obs["matched"]["cold"][4] = max(0, -val)
                late = decisions()
                late["matched"].update(actor=4, native=max(0, val))
                late["matched"]["forced"]["matched"] = [max(0, -val), max(0, val)]
                batch.append(e.contrasts(obs, late))
            rows.append(batch)
        count = 132
        expected = scalar(grid, count)
        actual = e.summarize(rows, 5, count)
        self.assertEqual(pack(actual), pack(e.summarize(rows, 5, count)))
        for name, div, factor in (
            ("learn/benefit", DEN, 1),
            (e.EXTRA[0], 3 * DEN, 1),
            (e.EXTRA[-1], 3 * DEN, 3),
        ):
            point = actual["effects"][name]
            self.assertEqual(point["denominator"], div * 40)
            self.assertEqual(point["total"], factor * sum(map(sum, grid)))
            for axis, draws in zip(e.METHODS, expected, strict=True):
                ci = point["intervals"][axis]
                for label, q in zip(
                    ("adjusted", "lo", "hi"), (Q(1, 1140), Q(1, 40), Q(39, 40)), strict=True
                ):
                    self.assertEqual(Q(*ci[label]), weights(draws, q) * factor / (40 * div))

    def test_names_are_fixed_even_after_serialization(self):
        import json

        rec = e.contrasts(subject(), decisions())
        table = [[dict(rec) for j in range(2)] for i in range(8)]
        self.assertEqual(e.summarize(table, 5, 12), e.summarize(json.loads(pack(table)), 5, 12))
        for row in table:
            for cell in row:
                cell["judge/replacement"] = cell.pop("judge/authority_margin")
        with self.assertRaises(ValueError):
            e.summarize(table, 5, 12)

    def test_deletion_and_block_guards(self):
        strong = e.contrasts(subject(), decisions())
        strong = {k: (3 if k in e.EXTRA else 1) * DEN // 200 for k in strong}
        grid = [[dict(strong) for _ in range(3)] for _ in range(8)]
        results = e.summarize(grid, 5, 10)
        self.assertTrue(results["decision"]["joint"])
        check = deepcopy(results["effects"])
        check["learn/benefit"]["total"] -= 1
        self.assertFalse(e.verdict(check, 3)["joint"])
        check = deepcopy(results["effects"])
        check[e.EXTRA[0]]["total"] -= 1
        result = e.verdict(check, 3)
        self.assertTrue(result["joint"])
        self.assertFalse(result["handoff"]["reaches_resolution"][e.EXTRA[0]])
        for i, block in enumerate(grid):
            for j, rec in enumerate(block):
                rec[e.EXTRA[1]] = int(i < 5)
                rec[e.EXTRA[2]] = int(j == 1)
        out = e.summarize(grid, 5, 51)
        self.assertEqual(out["effects"][e.EXTRA[1]]["signs"][0], 5)
        self.assertEqual(out["effects"][e.EXTRA[2]]["worst_without_journal"], 0)
        self.assertFalse(out["decision"]["joint"])
        self.assertEqual(out["decision"]["handoff"]["unsupported"], list(e.EXTRA[1:3]))


if __name__ == "__main__":
    unittest.main()
