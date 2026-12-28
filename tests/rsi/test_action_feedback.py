"""Synthetic checks for immutable decisions and delayed paired feedback."""
from dataclasses import FrozenInstanceError
from fractions import Fraction as Q
from itertools import product
from random import Random
from unittest import TestCase

from agent.scientist.evidence_lab.action_feedback import History, Ticket, initial


def accepted():
    return initial().begin(1, 1, None, mode="raw").close(1, None)


class ActionFeedbackTests(TestCase):
    def test_independent_bias_and_unselected_alternatives(self):
        start = initial()
        self.assertIsInstance(start, History)
        self.assertEqual((start.stack, start.generation, start.bias), ((0,), 0, (Q(), Q())))
        first = start.begin(1, 6, None, mode="raw")
        self.assertIsInstance(first, Ticket)
        self.assertEqual((first.action, first.scores, first.stack), ("accept", (6, None), (0, 1)))
        one = first.close(2, None)
        self.assertEqual(one.bias, (Q(-2), Q()))
        self.assertEqual(one.begin(2, 1, 0, mode="raw").action, "accept")
        second = one.begin(2, 1, 0, mode="learned")
        self.assertEqual((second.action, second.scores), ("reject", (Q(-1), Q())))
        # Both alternatives were declined. Both raw differences enter history.
        two = second.close(4, 5)
        self.assertEqual(two.bias, (Q(-1, 3), Q(5, 2)))
        third = two.begin(3, 2, 0, mode="learned")
        self.assertEqual(third.scores, (Q(5, 3), Q(5, 2)))
        self.assertEqual((third.action, third.stack), ("rollback", (0,)))
        last = third.close(0, -1)
        self.assertEqual(last.bias, (Q(-3, 4), Q(4, 3)))
        self.assertEqual((last.generation, last.active), (3, 0))

    def test_follow_up_cannot_change_current_vote(self):
        start = initial()
        ticket = start.begin(1, -2, None, mode="learned")
        better = ticket.close(4, None)
        worse = ticket.close(-8, None)
        self.assertEqual(ticket.scores, (Q(-2), None))
        self.assertEqual(ticket.action, "reject")
        self.assertEqual(start.bias, (Q(), Q()))
        self.assertEqual(better.stack, worse.stack)
        self.assertEqual(better.begin(2, -1, None, mode="learned").action, "accept")
        self.assertEqual(worse.begin(2, -1, None, mode="learned").action, "reject")
        self.assertEqual(better.begin(2, -1, None, mode="raw").action, "reject")
        self.assertFalse(hasattr(ticket, "begin"))
        with self.assertRaises(TypeError):
            start.begin(1, -2, None, mode="learned", follow_up=4)
        with self.assertRaises(FrozenInstanceError):
            ticket.action = "accept"
        with self.assertRaises(FrozenInstanceError):
            ticket.stack = (0, 1)
        with self.assertRaises(FrozenInstanceError):
            start.stack = (0, 1)

    def test_tie_priority_and_integer_bounds(self):
        self.assertEqual(initial().begin(1, 0, None, mode="raw").action, "reject")
        for x, y, action in ((0, 0, "reject"), (-1, 0, "reject"), (-1, -1, "reject"),
                             (1, 1, "rollback"), (2, 1, "accept"), (0, 1, "rollback")):
            for mode in ("raw", "learned"):
                ticket = accepted().begin(2, x, y, mode=mode)
                self.assertEqual(ticket.action, action)
                self.assertTrue(all(type(v) is Q for v in ticket.scores))
        extreme = initial().begin(1, -28800, None, mode="learned").close(28800, None)
        self.assertEqual(extreme.bias, (28800, 0))
        self.assertEqual(extreme.begin(2, 28800, None, mode="learned").scores, (57600, None))

    def test_close_uses_feasibility_before_acceptance_and_rollback(self):
        first = initial().begin(1, 1, None, mode="raw")
        with self.assertRaises(ValueError):
            first.close(0, 0)
        one = first.close(1, None)
        rolled = one.begin(2, 0, 2, mode="raw")
        with self.assertRaises(ValueError):
            rolled.close(1, None)
        two = rolled.close(1, -2)
        self.assertEqual(two.bias, (Q(1, 3), Q(-2)))
        with self.assertRaises(ValueError):
            two.begin(3, 0, 1, mode="learned")
        last = two.begin(3, 0, None, mode="learned")
        self.assertEqual((last.stack, last.scores), ((0, 3), (Q(1, 3), None)))
        self.assertEqual(last.close(0, None).bias, (Q(1, 4), Q(-2)))

    def test_order_and_arguments(self):
        start = initial()
        for offer in (True, 0, 1.0, 2, 3, 4):
            with self.assertRaises(ValueError):
                start.begin(offer, 1, None, mode="raw")
        for mode in ("point", "RAW", True, None, []):
            with self.assertRaises(ValueError):
                start.begin(1, 1, None, mode=mode)
        with self.assertRaises(TypeError):
            start.begin(1, 1, None, "raw")
        with self.assertRaises(ValueError):
            start.begin(1, 1, 0, mode="raw")
        one = accepted()
        for offer in (1, 3):
            with self.assertRaises(ValueError):
                one.begin(offer, 1, 0, mode="raw")
        with self.assertRaises(ValueError):
            one.begin(2, 1, None, mode="raw")
        ticket = one.begin(2, 1, 0, mode="raw")
        for value in (None, True, False, 1.0, Q(1), "1", -28801, 28801):
            for x, y in ((value, 1), (1, value)):
                with self.assertRaises(ValueError):
                    one.begin(2, x, y, mode="raw")
                with self.assertRaises(ValueError):
                    ticket.close(x, y)
        final = ticket.close(0, 0).begin(3, 0, 0, mode="learned").close(1, 0)
        with self.assertRaises(ValueError):
            final.begin(4, 1, 0, mode="learned")

    def test_complete_paths_against_explicit_residual_ledgers(self):
        rng = Random(481)
        for modes in product(("raw", "learned"), repeat=3):
            for _ in range(32):
                history = initial()
                stack = [0]
                ledger = {"accept": [0], "rollback": [0]}
                for g, mode in enumerate(modes, 1):
                    bias = {k: Q(sum(v), len(v)) for k, v in ledger.items()}
                    self.assertEqual(history.bias, (bias["accept"], bias["rollback"]))
                    available = ["rollback", "accept"] if len(stack) > 1 else ["accept"]
                    screen = {k: rng.randrange(-5, 6) for k in available}
                    scores = {"reject": Q()}
                    for k in available:
                        scores[k] = screen[k] + (bias[k] if mode == "learned" else Q())
                    decision = max(scores, key=scores.get)
                    ticket = history.begin(g, screen["accept"], screen.get("rollback"), mode=mode)
                    self.assertEqual(ticket.action, decision)
                    self.assertEqual(ticket.scores, (scores["accept"], scores.get("rollback")))
                    if decision == "accept":
                        stack.append(g)
                    elif decision == "rollback":
                        stack.pop()
                    check = {k: rng.randrange(-5, 6) for k in available}
                    for k in available:
                        ledger[k].append(check[k] - screen[k])
                    history = ticket.close(check["accept"], check.get("rollback"))
                    self.assertEqual(history.stack, tuple(stack))
                    self.assertEqual(history.bias, tuple(Q(sum(v), len(v)) for v in ledger.values()))
