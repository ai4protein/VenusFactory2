"""Exact attainable changes on artificial choices. No article data."""
import copy
import unittest

import article_bounds as a
from test_sealed_routes import random_trial


def record():
    worker, trial, offers = random_trial()
    return worker.evaluate(offers, trial.support, trial.target.document).archive()


def masks():
    common = ((1 << 14) - 1) << 6
    return [common | v for v in range(64) if v.bit_count() == 2]


class Shared(unittest.TestCase):
    def test_maximum(self):
        options = masks()
        terms = [(options[:4], options[-4:]), (options[6:10], options[2:6])]
        c = a.coefficient(terms)
        scores = [sum(6 * ((x & bits).bit_count() - (y & bits).bit_count())
                      for lhs, rhs in terms for x, y in zip(lhs, rhs)) for bits in range(64)]
        self.assertEqual(max(scores), a.capacity(c))
        self.assertGreater(a.capacity(c), 0)
        self.assertEqual(min(scores), -max(scores))
        self.assertEqual(scores, [a.applied(c, k) for k in range(64)])

    def test_cancellation(self):
        x, y = masks()[0], masks()[-1]
        changed = a.coefficient([((x,), (y,))])
        opposite = a.coefficient([((y,), (x,))])
        self.assertEqual(a.capacity(changed), 48)
        self.assertEqual(a.capacity([v + w for v, w in zip(changed, opposite)]), 0)
        self.assertEqual(a.capacity(a.coefficient([((x, y, y), (y, x, y))])), 0)
        with self.assertRaises(ValueError):
            a.coefficient([((x,), (y, x, x))])
        with self.assertRaises(ValueError):
            a.capacity([1, 2])
        with self.assertRaises(ValueError):
            a.indices(0)

    def test_all_positions(self):
        row = record()
        picks = a.selections(row)
        original, coefficients = a.decompose(row)
        for j in range(80):
            observed = a.comparison(picks, 1 << j)
            self.assertEqual(list(observed.values()), [c[j] for c in coefficients])
        for test, vector in zip(a.TESTS, coefficients, strict=True):
            labels = sum(1 << j for j, value in enumerate(vector) if value > 0)
            self.assertEqual(a.comparison(picks, labels)[test.name], a.capacity(vector))
        self.assertEqual(len(original), 32)
        forged = copy.deepcopy(row)
        forged["bounds"] = [x + 1 for x in row["bounds"]]
        with self.assertRaises(ValueError):
            a.decompose(forged)

    def test_weighting(self):
        obj = a.Envelope()
        unit = record()
        for _ in range(11):
            obj.update(unit)
        with self.assertRaises(ValueError):
            obj.bounds(0)
        obj.update(unit)
        groups = [[panel, j % a.VENUES[panel], "x", j < (15 if panel == "same" else 5)]
                  for panel in a.PANELS for j in range(a.SAMPLES[panel] // 12)]
        saved = dict.fromkeys(range(226), obj)
        scope = dict.fromkeys(a.PANELS, dict(comparisons=[
            dict(test=t.name, numerator=n, denominator=384) for t, n in zip(a.TESTS, unit["bounds"])]))
        example = list(a.estimates(groups, saved, scope))
        self.assertEqual(len(example), 128)
        self.assertEqual(set(v[3] for v in example), {93, 108, 113, 118})
        for v in example:
            self.assertTrue(0 <= v[7] == v[6] <= v[5])
            self.assertEqual(v[10], v[3] if v[7] else 0)
        with self.assertRaises(ValueError):
            a.layout(groups[1:], "same", False)


if __name__ == "__main__":
    unittest.main()
