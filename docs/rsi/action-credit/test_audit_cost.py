"""Exhaustive small integer checks, with no archive or model calls."""
from itertools import product
import unittest

import audit_cost


class CostAudit(unittest.TestCase):
    def test_integer_grid(self):
        for a, b, c in product(range(-4, 5), repeat=3):
            with self.subTest(a=a, b=b, c=c):
                action, fields = audit_cost.assess(a, b, c)
                enter = a > 0
                keep = a + b > 0
                self.assertEqual(action, "R" if not enter else ("A" if keep else "W"))
                trial = b + c * keep
                oracle = b + max(c, 0)
                expected = max(0, oracle) - enter * trial
                self.assertEqual(fields["oracle_entry"], max(0, oracle) - enter * oracle)
                self.assertEqual(fields["continuation"], enter * (oracle - trial))
                self.assertEqual(fields["total"], expected)
                self.assertEqual(fields["positive_regret"], int(expected > 0))
                self.assertEqual(fields["terminal_sign"], int(c * (1 - 2 * enter * keep) > 0))
                self.assertEqual(fields["terminal_sign"] - fields["positive_regret"],
                                 fields["terminal_wrong_no_regret"] - fields["terminal_right_with_regret"])
                if enter:
                    self.assertNotIn("helpful_trial", fields)
                    self.assertNotIn("trial_disagrees", fields)
                else:
                    self.assertEqual(fields["helpful_trial"], int(trial > 0))
                    self.assertEqual(fields["trial_disagrees"], int((trial > 0) != (c > 0)))

    def test_oracle_and_reference_trial_can_differ(self):
        # After a refusal, forced entry would lead the reference to withdraw.
        _, fields = audit_cost.assess(-1, -2, 3)
        self.assertEqual(fields["helpful_trial"], 0)
        self.assertEqual(fields["total"], 1)
        self.assertEqual(fields["terminal_sign"], 1)

    def test_strict_boundaries(self):
        self.assertEqual(audit_cost.assess(0, 4, 0)[0], "R")
        action, fields = audit_cost.assess(1, -1, 0)
        self.assertEqual(action, "W")
        self.assertEqual(fields["terminal_sign"], 0)
        self.assertEqual(fields["terminal_right_with_regret"], 1)
        self.assertEqual(fields["continuation"], 0)
        for invalid in (False, 1.0, "0"):
            with self.assertRaises(TypeError):
                audit_cost.assess(invalid, 0, 0)
