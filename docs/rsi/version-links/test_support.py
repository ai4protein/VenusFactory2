"""Synthetic cases for fixed-history opportunity bounds. No ledger required."""

from fractions import Fraction as Q
from itertools import permutations, product
import unittest

from correction import decide
import support


def offer(x, y, b, c):
    return tuple(map(Q, (x, y, b, c)))


def waves(*groups):
    return tuple(tuple(group) + (None,)*(4-len(group)) for group in groups + ((),)*(5-len(groups)))


LAST = {"entry": "last", "keep": "last"}


class SupportTest(unittest.TestCase):
    def test_failures_neither_history_nor_free_observations(self):
        result = support.audit(waves((), (offer(1, 1, 1, 1),)), LAST)
        totals = result["all"]
        self.assertEqual((totals["scheduled"], totals["delivered"], totals["missing"]), (16, 1, 15))
        for stage in ("entry", "keep"):
            self.assertEqual(totals[stage]["empty"], 1)
        self.assertEqual(totals["possible"]["action"], 0)
        self.assertEqual(totals["order"]["mean_max_abs"], "0")
        self.assertEqual(result["by_generation"]["5"]["missing"], 4)

    def test_zero_mass_is_distinct_from_no_match(self):
        data = waves((offer(1, 1, 0, 0),),
                     (offer(1, 1, 0, 1), offer(1, 1, 1, 1), offer(0, 0, 1, 1)))
        first, second, third = support.audit(data)["rows"][:3]
        self.assertEqual(first["entry"]["status"], "all_zero")
        self.assertEqual(first["keep"]["status"], "all_zero")
        self.assertEqual(second["entry"]["status"], "all_zero")
        self.assertEqual(second["keep"]["status"], "empty")
        self.assertEqual(third["entry"]["status"], "empty")

    def test_strict_asymmetric_boundary_agrees_with_extreme_trees(self):
        history = [(1, 0, Q(-1), False), (1, 1, Q(3), True)]
        eps = Q(1, 10**20)
        for u, status in ((8+eps, "above"), (8, "variable"), (0, "variable"),
                          (-8+eps, "variable"), (-8, "below_or_equal"), (-8-eps, "below_or_equal")):
            stage = support._stage(Q(u), history, Q(1))
            self.assertEqual(stage["status"], status)
            answers = {decide(t, Q(u), Q(), tuple(r[2:] for r in history)) for t in (-4, 4)}
            self.assertEqual(len(answers) == 2, stage["variable_nonzero"])

    def test_fixed_forced_keep_on_rejected_offer(self):
        # x+y < 0 but x+y+b > 0. The history still includes c.
        result = support.audit(waves((offer(-1, -1, 3, 7),), (offer(-1, -1, 3, -3),)))
        row = result["rows"][0]
        self.assertEqual(row["entry"]["scale"], "5")
        self.assertEqual(row["keep"]["scale"], "7")
        self.assertFalse(row["entry"]["variable_nonzero"])
        self.assertTrue(row["keep"]["variable_nonzero"])
        self.assertFalse(row["fixed_entry_keep_nonzero"])
        self.assertTrue(row["possible"]["payoff"])
        self.assertEqual(row["possible"]["max_abs"], "3/2")
        self.assertEqual(result["all"]["possible"]["mean_max_abs"], "3/32")

    def test_order_must_be_shared_between_decisions(self):
        # Both latest matched groups are identical. The possible action pairs
        # are acceptance and refusal. A withdrawal would change value, but no
        # permutation can produce one because both decisions move together.
        data = waves((offer(1, 1, 1, 1), offer(1, 1, 1, -3)),
                     (offer("1/10", "1/10", "1/10", "-1/10"),))
        row = support.audit(data, LAST)["rows"][0]
        self.assertTrue(row["order"]["entry"] and row["order"]["forced"])
        self.assertTrue(row["order"]["action"])
        self.assertFalse(row["order"]["payoff"])
        self.assertTrue(row["possible"]["payoff"])

    def test_only_last_matching_wave_matters(self):
        data = waves((offer(1, 1, 1, 1), offer(1, 1, 1, -3)),
                     (offer(1, 1, -3, 0),), (), (offer("1/10", "1/10", "1/10", 5),))
        row = support.audit(data, {"entry": 0, "keep": "last"})["rows"][8]
        self.assertEqual((row["entry"]["matched"], row["keep"]["matched"]), (3, 2))
        self.assertTrue(row["order"]["forced"])
        self.assertEqual(row["order"]["max_abs"], "5/2")

    def test_no_changes_to_later_history_and_compare_all_orders(self):
        # Brute-force all earlier wave orders, independently of support._order.
        a = (offer(2, 1, 1, 1), offer(1, 1, 1, -3), offer(0, -1, 2, -1))
        b = (offer(2, 1, -1, -2), offer(1, 1, -3, 1), offer(0, -1, -1, 2))
        c = (offer("1/10", "1/10", "1/10", 3), offer(-1, 0, 2, 3))
        baseline = support.audit(waves(a, b, c))
        for rule in (LAST, {"entry": 4, "keep": -4}, {"entry": "rate", "keep": "avg"}):
            result = support.audit(waves(a, b, c), rule)
            self.assertEqual(result["all"]["possible"], baseline["all"]["possible"])
            for p, (x, y, trial, terminal) in enumerate(c):
                outcomes = []
                for earlier, later in product(permutations(a), permutations(b)):
                    entry, keep = [], []
                    for u, v, t, s in earlier+later:
                        if (u+v > 0) == (x+y > 0):
                            k = u+v+t > 0
                            entry.append(((t+k*s)/2, u+v > 0))
                            if (t > 0) == (trial > 0):
                                keep.append((s, k))
                    e = decide(rule["entry"], (x+y)/2, abs(x-y)/2, tuple(entry))
                    k = decide(rule["keep"], (x+y+trial)/3, abs(x-y)/2, tuple(keep))
                    outcomes.append((e, k, (trial+k*terminal)/2 if e else Q()))
                report = result["rows"][4+p]["order"]
                for index, key in enumerate(("entry", "forced", "payoff")):
                    self.assertEqual(report[key], len({r[index] for r in outcomes}) > 1)
                largest = max(abs(r[2]-outcomes[0][2]) for r in outcomes)
                self.assertEqual(Q(report["max_abs"]), largest)

    def test_shape_and_exact_arithmetic(self):
        for bad in ((), waves()[:4], waves(((1, 1, 1, 1),)), waves((offer(1, 1, 1, 1),)*5)):
            with self.assertRaises(ValueError):
                support.audit(bad)


if __name__ == "__main__":
    unittest.main()
