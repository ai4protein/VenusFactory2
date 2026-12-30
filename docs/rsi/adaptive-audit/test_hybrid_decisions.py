from dataclasses import replace
import unittest

import hybrid_decisions as h
from test_batch_walk import random_rule
from test_decision_tracks import fixture

np = h.np


def artificial(n=3):
    choices, ref, bank = fixture(n)
    original = h.traces.generate(0, choices, ref, bank)
    grouped = {arm: h.traces.slow.programs(choices[0, arm]) for arm in h.ARMS}
    return original, grouped, ref, bank, choices


class Combinations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.args = artificial()
        cls.data = h.compute(*cls.args[:4], False)

    def test_local_discovery(self):
        from importlib.util import find_spec
        self.assertEqual(find_spec("test_collection").origin, str(h.ROOT/"test_collection.py"))

    def test_rule_members(self):
        x, y = random_rule(151), random_rule(7821)
        for k in range(8):
            z = h.hybrid(x, y, k)
            self.assertEqual(z.probe, (y if k & 1 else x).probe)
            for member in ("install", "restore"):
                self.assertEqual(getattr(z, member), getattr(y if k & 2 else x, member))
            self.assertEqual(z.update, (y if k & 4 else x).update)
            self.assertEqual((x.rank, x.select), (z.rank, z.select))
        self.assertEqual(h.altered(x, replace(x, select=y.select, rank=y.rank)), (False,)*3)
        with self.assertRaises(ValueError):
            h.hybrid(x, y, -1)
        with self.assertRaises(ValueError):
            h.hybrid(x, y, True)

    def test_independent(self):
        fast, detail, count = self.data
        slow, receipt, other = h.compute(*self.args[:4], True)
        np.testing.assert_array_equal(fast, slow)
        self.assertEqual(fast.shape, (120, 3, 5))
        self.assertEqual((detail, count), (receipt, other))
        self.assertLess(count, 120)

    def test_encoding(self):
        actions = self.data[0]
        obj = h.record(0, actions, "3"*64)
        np.testing.assert_array_equal(actions, h.read_actions(obj, 0, 3, "3"*64))
        for alteration in (dict(shape=[5, 120, 3]), dict(block=2), dict(order=[]),
                           dict(sha256="0"*64), dict(actions=obj["actions"][:-4])):
            with self.assertRaises(ValueError):
                h.read_actions(obj | alteration, 0, 3, "3"*64)
        wrong = actions.copy()
        wrong[1, 2, 0] = 2
        with self.assertRaises(ValueError):
            h.record(0, wrong, "3"*64)

    def test_trace_detects_mutation(self):
        start, grouped, ref, bank, _ = self.args
        wrong = start.copy()
        wrong[0, 0, 2, 12] += 1
        with self.assertRaises(ValueError):
            h.compute(wrong, grouped, ref, bank, False)


if __name__ == "__main__":
    unittest.main()
