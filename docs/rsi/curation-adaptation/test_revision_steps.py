"""Recover arithmetic from invented ledgers with omissions and unequal weights."""
from copy import deepcopy
import unittest

import recount
import revision_steps as r
from test_sealed_routes import random_trial


class Evolution(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        session, pair, block = random_trial()
        cls.record = session.evaluate(block, pair.support, pair.target.document).archive()

    def test_stack_separation_and_reunion(self):
        menu = [1] * 6
        before = [[0, 0, 0, 0]] * 5
        after = [[1, 0, 1, 0], [0, 0, 1, 0], [2, 0, 0, 0], [0, 0, 0, 0], [1, 0, 5, 0]]
        a = list(r.stacks(before, menu))
        b = list(r.stacks(after, menu))
        self.assertEqual([z[1] for z in r.classify(a, b)],
                         ["together", "separate", "separate", "rejoined", "rejoined"])
        self.assertEqual({z[1] for z in r.classify(b, b)}, {"together"})
        for first in ([2, 0, 0, 0], [1, 0, 0, 0], [3, 0, 0, 0], [0, 0, 6, 0]):
            with self.assertRaises(ValueError):
                list(r.stacks([first] + before[1:], menu))
        with self.assertRaises(ValueError):
            list(r.stacks(after, [1, None, 1, 1, 1, 1]))

    def targets(self, labels=None, weights=(1,), n=12, modify=False):
        inputs = self.record
        ids = list(range(len(weights)))
        source = [(k, inputs) for k in ids for _ in range(n)]
        final = None
        if labels is not None:
            mean = [recount.precision(recount.selections(inputs), x) for x in labels]
            scores = {(name, r.ARMS[arm], g):
                      sum(s[name, arm, g] * w for s, w in zip(mean, weights, strict=True)) / sum(weights)
                      for name, arm, g in mean[0]}
            if modify:
                scores["Z", "matched", 3] += 0.001
            final = (dict(enumerate(labels)), {"panel": scores})
        return r.compute([["panel"]] * len(weights), ids, source,
                         {"panel": dict(enumerate(weights))}, final)

    def test_equal_and_changed(self):
        unscored, empty = self.targets()
        self.assertEqual(empty, [])
        self.assertEqual(len(unscored), 270)
        for target in (0, (1 << 80) - 1):
            observed, all_rows = self.targets([target])
            self.assertEqual(unscored, observed)
            self.assertTrue(all(z[-1] == 0 for z in all_rows))
        self.assertGreater(sum(v[8] for v in unscored), 0)
        self.assertTrue(all(z[7] == 0 for z in unscored if z[3:5] == ["S", "first_turn"]))

    def test_counts_are_not_effects(self):
        truth = int("7A29" * 5, 16)
        opposite = truth ^ (2**80 - 1)
        _, scores = self.targets([truth, opposite], (1, 1))
        self.assertTrue(all(v[-1] == 0 for v in scores))
        self.assertTrue(any(v[-4] > 0 for v in scores))
        before, changed = self.targets([truth, opposite], (1, 5))
        self.assertTrue(any(row[-1] for row in changed))
        for early, final in zip(before, changed, strict=True):
            self.assertEqual(early[:5], final[:5])
            self.assertEqual(final[-1], (final[-4] - final[-3]) / final[-2])
            self.assertLessEqual(abs(final[-1]), early[-1])

    def test_no_silent_change(self):
        with self.assertRaises(ValueError):
            self.targets(n=11)
        with self.assertRaises(ValueError):
            self.targets([0], modify=True)
        data = deepcopy(self.record)
        data["choices"] = data["choices"][:-1]
        with self.assertRaises(ValueError):
            list(r.emit(data))


if __name__ == "__main__":
    unittest.main()
