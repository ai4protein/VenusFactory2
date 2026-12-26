"""Hand-calculated retrieval examples, with no archive or scorer imports."""
from collections import Counter
from itertools import product
import unittest

from scripts.evidence_lab import check_passage_policy as audit


RULE = dict(gate=0, carry=0, cuts=[0]*9)


class PassagePolicyAudit(unittest.TestCase):
    def test_weighted_fit_and_distinct_scores(self):
        history = Counter({(1, 1, -4): 2, (1, 0, 9): 1, (2, -3, -7): 1, (3, 1, 2): 1})
        self.assertEqual(audit.fit(RULE, history), (2, -1, False))
        history[1, 1, -4] += 1
        self.assertEqual(audit.fit(RULE, history), (2, 2, False))
        # The two new rules can make opposite choices on the same records.
        cases = Counter({(2, 2, 6): 2, (3, -1, 4): 1})
        costs = audit.assess(RULE, None, (2, 2, True), cases)
        self.assertEqual(costs, {"mm": 5, "continue": 1, "permit": 5,
                                 "x": 13, "xy": 5, "all": 1})
        self.assertTrue(all(type(v) is int for v in costs.values()))

    def test_reject_on_gate_equality_and_never_reopen(self):
        history = Counter({(0, 5, 7): 3, (-1, -2, -8): 4})
        self.assertEqual(audit.fit(RULE, history), (None, None, False))
        # These cutoffs would continue both candidates if a trial had begun.
        values = audit.assess(RULE, object(), (-100, -100, True), history)
        self.assertEqual(values, {"mm": 36, "continue": 36, "x": 36, "xy": 36,
                                  "permit": 36, "all": 40})

    def test_no_rounding_and_strict_terminal_threshold(self):
        rule = dict(RULE, carry=25)
        # The weighted signal is exactly zero for the first proposal, then
        # one quarter for the second. Equality withdraws the first only.
        cases = Counter({(3, -1, 5): 2, (4, -1, -8): 1})
        values = audit.assess(rule, None, (3, 2, False), cases)
        self.assertEqual(values, {"mm": 21, "continue": 11, "x": 21, "xy": 21,
                                  "permit": 11, "all": 11})

    def test_all_sign_cells_with_zero(self):
        for index, (x, y) in enumerate(product((-1, 0, 1), repeat=2)):
            cuts = [-10001]*9
            cuts[index] = 10000
            rule = dict(gate=-2, carry=50, cuts=cuts)
            with self.subTest(index=index):
                case = Counter({(x, y, -3): 1})
                fit = audit.fit(rule, case)
                self.assertEqual(fit, (x, x+y, True))
                scores = audit.assess(rule, None, fit, case)
                self.assertEqual(scores["permit"], max(0, -y))
                self.assertEqual(scores["mm"], scores["continue"]-3)

    def test_ties_disable_or_minimize_withdrawal(self):
        rule = dict(RULE, cuts=[10000]*9)
        neutral = Counter({(1, 2, -5): 2, (1, 2, 10): 1})
        self.assertEqual(audit.fit(rule, neutral), (None, None, False))
        ties = Counter({(4, 0, -5): 1, (3, 0, 5): 1, (2, 0, 0): 1, (1, 0, -5): 1})
        self.assertEqual(audit.fit(rule, ties), (1, 1, True))
        self.assertEqual(audit.fit(rule, Counter(dict(reversed(ties.items())))), (1, 1, True))

    def test_invalid_counts(self):
        for cases in [Counter(), *(Counter({(1, 2, 3): n}) for n in (False, True, 0, -1, 1.0))]:
            with self.assertRaises(ValueError):
                audit.fit(RULE, cases)
            with self.assertRaises(ValueError):
                audit.assess(RULE, None, (None, None, False), cases)


if __name__ == "__main__":
    unittest.main()
