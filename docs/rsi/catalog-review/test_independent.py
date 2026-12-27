"""Synthetic scoring checks. No campaign files or saved observations."""
from copy import deepcopy
from fractions import Fraction as F
from types import SimpleNamespace
from unittest import TestCase

import independent
import metrics
from procedure import Rule, votes


def example():
    raw = [[0, 0, 1, 3], [1, 1, 2, 0], [2, 2, 1, 3], [3, 0, 1, 0],
           [3, 1, 3, 2], [1, 3, 0, 3], [2, 1, 0, 1], [0, 3, 0, 2]]
    test = dict(year=2021, calibration=raw+raw[2:6], rows=raw[::-1],
                groups=[0, 1, 0, 3, 4, 3, 6, 3])
    rules = [
        Rule(dict(entry=1, keep=0)),
        Rule(dict(entry="u", keep="trial_delta")),
        Rule(dict(entry=["sub", "avg", "over"], keep=["add", "prefix_delta", "trial_delta"])),
        Rule(dict(entry=["ifpos", "n", ["sub", "rate", 0.5], "u"],
                  keep=["sub", "under", "over"])),
        Rule(dict(entry=["add", "u", ["mul", "n", "last"]],
                  keep=["max", ["min", "mag", "avg"], "trial_delta"])),
        Rule(dict(entry=["div", "u", ["abs", "d"]], keep=["sub", "d", "mag"])),
    ]
    initial = rules[:3]
    series, policies = {}, []
    for i in range(3):
        for j, arm in enumerate(("aligned", "reassigned", "unaided")):
            events, updates = [], []
            for g in range(1, 4):
                active, offered = rules[(i+j+g) % 6], rules[(i+2*j+g+1) % 6]
                events.append(SimpleNamespace(approved=active, submitted=offered, decision="revise"))
                updates.append(dict(active=active.to_data(), submitted=offered.to_data()))
            policies.append(dict(line=i, arm=arm, updates=updates))
            series[i, arm] = SimpleNamespace(receipts=events, evaluate=votes)
    results = metrics.analyse(series, initial, test, raw[:5], [0, 1, 2])
    return test, policies[::-1], [rule.to_data() for rule in initial], results


class Independent(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = example()

    def test_complete_profiles_and_intervals(self):
        self.assertTrue(independent.check(*self.fixture))

    def test_disagreement(self):
        test, programs, founders, results = deepcopy(self.fixture)
        results["intervals"]["learn_reassigned"]["interval"][1] += 1
        with self.assertRaisesRegex(ValueError, "learn_reassigned"):
            independent.check(test, programs, founders, results)
        results["profiles"]["aligned"][2]["common"]["forced_keep"] += 1
        with self.assertRaisesRegex(ValueError, "forced_keep"):
            independent.check(test, programs, founders, results)

    def test_no_audit_vote_and_forced_action(self):
        rule = dict(entry=0, keep="trial_delta")
        rows = [independent._row([3, 2, 3, z]) for z in (0, 3)]
        # Refusal always spends both periods at 1/4. The forced alternative
        # predicts 4/5 at audit, independently of the observed audit result.
        values = list(independent._evaluate(rule, [], rows, False))
        self.assertEqual(values, [(750, 1536, False, False, True),
                                  (1350, 96, False, False, True)])

    def test_arithmetic_boundaries(self):
        evaluate = independent._value
        self.assertEqual(evaluate(["div", 1, 0.000001], {}), 32)
        self.assertEqual(evaluate(["div", 1, ["mul", 0.000001, 0.5]], {}), 0)
        self.assertEqual(evaluate(["ifpos", 0, 1, 0.01], {}), F(1, 100))
        self.assertEqual(evaluate(["add", ["mul", 8, -8], 3], {}), -29)
