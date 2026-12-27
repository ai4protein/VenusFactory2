"""No model, data, private state or service required."""

from dataclasses import FrozenInstanceError
from fractions import Fraction as Q
from itertools import product
import unittest

from agent.scientist.evidence_lab.revision_monitor import Monitor, POLICIES


P, S = "0"*64, "1"*64


class Restoration(unittest.TestCase):
    def test_shadow_choice_is_not_restoration(self):
        for action in "RWA":
            choice = Monitor("history").review(P, S, action, Q(-1))
            self.assertTrue(choice.restore)
            self.assertEqual(choice.restored, action == "A")
            self.assertEqual(choice.installed, S if action == "A" else P)
            self.assertEqual(choice.active, P)
            self.assertEqual(choice.finish(Q(5)).history[0].regret, Q(5))

    def test_delayed_errors_change_the_next_decision(self):
        for m, d in ((1, -3), (-1, 3)):
            state = Monitor("history")
            first = state.review(P, S, "A", Q(m))
            after = first.finish(Q(d))
            again = after.review(first.active, P if first.active == S else S, "A", Q(m))
            self.assertEqual(again.restored, m > 0)
            self.assertEqual(first.restored, m < 0)
            self.assertEqual(after.history[0].regret, 3)
            self.assertEqual(again.support, 1)
            self.assertEqual(again.evidence, m+d)
            self.assertEqual(state.history, ())

    def test_missing_or_identical_offers(self):
        for policy in POLICIES:
            state = Monitor(policy)
            for proposal, action in ((None, "F"), (P, "R"), (P, "W"), (P, "A")):
                key = (P, proposal, action)
                event = state.review(*key, Q())
                self.assertEqual(event.active, P)
                self.assertFalse(event.restore)
                self.assertIs(event.finish(Q()), state)
                with self.assertRaises(ValueError):
                    event.finish(Q(1))
                with self.assertRaises(ValueError):
                    state.review(*key, Q(-1))

    def test_negative_control_and_ties(self):
        for policy, signals in zip(POLICIES, (False, True, False, True, False), strict=True):
            after = Monitor(policy).review(P, S, "R", Q(2)).finish(Q(-5))
            choice = after.review(P, S, "A", Q(1))
            self.assertEqual(choice.restored, signals)
            tie = after.review(P, S, "A", Q(5))
            self.assertEqual(tie.restored, policy == "always")
            self.assertEqual(after.review(P, S, "A", Q()).support, 0)

    def test_disjoint_histories_and_future_isolation(self):
        for m, d in product(range(-1, 2), repeat=2):
            early = Monitor("history").review(P, S, "A", Q(m))
            sealed = early.active
            branch = early.finish(Q(d))
            self.assertEqual(early.active, sealed)
            for n in range(-1, 2):
                next_review = branch.review(P, S, "W", Q(n))
                self.assertEqual(next_review.support, int(m == n))
                self.assertEqual(next_review.evidence, n + (m == n)*d)
            with self.assertRaises(FrozenInstanceError):
                early.restore = True

    def test_input_validation(self):
        with self.assertRaises(ValueError):
            Monitor("unknown")
        s = Monitor("history")
        for fields in ((P, S, "F"), (P, None, "W"), ("", S, "A"),
                       (P, S, ""), (P, S, "AR"), (P, "Z"*64, "A")):
            with self.assertRaises(ValueError):
                s.review(*fields, Q())
        for bad in (None, True, 1.0, 1):
            with self.assertRaises(TypeError):
                s.review(P, S, "A", bad)
            with self.assertRaises(TypeError):
                s.review(P, S, "A", Q()).finish(bad)


if __name__ == "__main__":
    unittest.main()
