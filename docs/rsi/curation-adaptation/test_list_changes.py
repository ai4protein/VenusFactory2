"""Compare counts and gains from the selected positions with independent precision estimates."""
from collections import Counter
import copy
import unittest

import list_changes as a
import recount
from test_sealed_routes import random_trial


class Lists(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        session, pair, block = random_trial()
        cls.record = session.evaluate(block, pair.support, pair.target.document).archive()

    def observed(self, target=None, weights=(1,), count=12, perturb=False):
        inputs = self.record
        ids = list(range(len(weights)))
        source = [(j, inputs) for j in ids for _ in range(count)]
        journal = {"same": dict(enumerate(weights))}
        expected = outcomes = None
        if target is not None:
            outcomes = dict(enumerate(target))
            scores = [recount.precision(recount.selections(inputs), k) for k in target]
            expected = {"same": {(key, a.ARMS[arm], g): sum(s[key, arm, g] * w for s, w in zip(scores, weights))
                                 / sum(weights) for key, arm, g in scores[0]}}
            if perturb:
                expected["same"]["L*", "matched", 5] += 0.001
        return a.compute([["same"]] * len(weights), ids, source, journal, {"same": 12 * len(weights)},
                         outcomes, expected)

    def test_stage_agreement(self):
        early, none = self.observed()
        second, values = self.observed([0])
        self.assertFalse(none)
        self.assertEqual(second, early)
        self.assertEqual(len(values), 117)
        self.assertTrue(all(row[-1] == 0 and row[6] == row[9] for row in values))
        self.assertTrue(any(row[6] for row in values))
        for row in early:
            if row[1] == "succession_vs_G1":
                self.assertLessEqual(row[6], row[-2])
            else:
                self.assertEqual(row[-2], None)
        _, full = self.observed([(1 << 80) - 1])
        self.assertEqual(full, values)

    def test_opposing_effects(self):
        target = int("37bd" * 5, 16)
        inverse = target ^ ((1 << 80) - 1)
        _, equal = self.observed([target, inverse], (1, 1))
        self.assertTrue(all(row[-1] == 0 for row in equal))
        self.assertTrue(any(row[-2] > 0 for row in equal))
        _, weighted = self.observed([target, inverse, 0], (3, 1, 2))
        self.assertTrue(any(row[-1] != 0 for row in weighted))
        for row in weighted:
            self.assertAlmostEqual(row[-3] - row[-2], row[-1])

    def test_reject(self):
        with self.assertRaises(ValueError):
            self.observed([0], perturb=True)
        with self.assertRaises(ValueError):
            self.observed(count=11)
        mask = (1 << 16) - 1
        with self.assertRaises(ValueError):
            a.add(Counter(), 1, 1, mask, mask << 1, None, 1, 1)
        item = copy.deepcopy(self.record)
        item["choices"].pop()
        with self.assertRaises(ValueError):
            list(a.tests(item))
        with self.assertRaises(ValueError):
            a.add(Counter(), 1, 0, mask, mask, None, 1, -1)


if __name__ == "__main__":
    unittest.main()
