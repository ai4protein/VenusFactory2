"""End-to-end screen on artificial ranks and deliberate removal of distinguishing information."""

from unittest import TestCase

from feasibility import prices, setup, summary
from masked import assignment
from test_trial import invented
from trial import chosen
from valuation import GAP, METHOD, SLOTS, confirm, held, score, support, top, unique


class Checks(TestCase):
    def test_cutoff(self):
        self.assertEqual(top((1, 1, 0)), (0, 1))
        self.assertIsNone(unique((1, 1, 0), 1))
        self.assertEqual(unique((1, 2, 4), 2), 2)
        self.assertIsNone(unique((1, 2, 3), 2))
        methods = (0, 1, 2) * 8
        result = support(
            {0: methods},
            {0: (0,) * 24},
            {0: ((0, GAP * METHOD, 1),) * 24},
            {0: ((2, 0, 1),) * 24},
            METHOD,
        )
        self.assertEqual(result["journal"]["informative"], 1)
        self.assertEqual(result["count"]["informative"], 24)
        self.assertNotIn("error_2", result["count"])
        self.assertEqual(result["count"]["error_0"], 8)
        self.assertNotIn("best_1", result["count"])
        self.assertFalse(confirm([result] * 4, 100)["available"])

    def test_constant_cannot_qualify(self):
        groups = assignment(range(84), range(84, 212))
        data = {j: (((250000,) * 4,) * 8,) * 4 for j in range(84)}
        s = summary(data, groups)
        self.assertFalse(s["qualified"])
        for part in s["screen"].values():
            self.assertFalse(part["available"])
            self.assertEqual(part["sum_delta"], 0)
            self.assertEqual(part["paired_n"], 32)
            self.assertEqual(part["decisions"]["decisions"], 32 * SLOTS)
            self.assertEqual(part["decisions"]["restore_eligible"], 0)
            self.assertEqual(part["journals"].get("switch", 0), 0)

    def test_positive_signal(self):
        groups = assignment(range(84), range(84, 212))
        data = invented(84)
        s = summary(data, groups)
        self.assertTrue(s["qualified"])
        self.assertEqual(s["screen"]["approval"]["decisions"]["reused_restore"], 0)
        self.assertTrue(s["screen"]["approval"]["journals"]["choice_2"] >= 8)

    def test_gate_reward_rebuild(self):
        from controls import REFERENCE

        data = invented()
        ids = [8, 9, 10]
        batches = [[0, 1], [2, 3], [4, 5], [6, 7]]
        env = setup(data, batches, ids)
        for rotate in (True, False):
            secret = held(data, ids, rotate)
            method, gate = prices(env, secret)
            for j in ids:
                for k, probe in enumerate(env.probes[j]):
                    for i, action in enumerate(probe.methods):
                        picks = env.bank[REFERENCE[action]][j]
                        methods = chosen(env.questions[j], picks)
                        total = sum(sum(secret[j][m]) for m in methods)
                        self.assertEqual(total, gate[j][k][i])
                        self.assertEqual(score(picks, method[j]), total)
        with self.assertRaises(ValueError):
            setup(data, batches, [1, 10])
