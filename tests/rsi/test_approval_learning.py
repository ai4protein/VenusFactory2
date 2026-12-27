"""Synthetic checks of chronological, policy-level approval feedback."""
from dataclasses import FrozenInstanceError, replace
from fractions import Fraction as Q
from unittest import TestCase

from agent.scientist.evidence_lab.approval_learning import Case, History


def case(key, decision="reject", margin=Q(), fragility=Q()):
    return Case(key, decision, margin, fragility)


class ApprovalLearning(TestCase):
    def test_cold_start_order_and_isolation(self):
        rows = (case("a", "revise", Q(1, 2)), case("b", "revert", Q(-1)), case("c"))
        history = History()
        ticket = history.lock(0, rows)
        expected = tuple(dict(original=Q(), margin=m, type=m, full=m, shifted=m)
                         for m in (Q(1, 2), Q(-1), Q()))
        self.assertEqual(ticket.predictions, expected)
        self.assertTrue(all(type(x) is Q for row in ticket.predictions for x in row.values()))
        ticket.predictions[0]["full"] = Q(7)
        learned = ticket.close(1, (Q(1), Q(-1), Q(1)))
        self.assertEqual(ticket.predictions, expected)
        probe = (case("d"),)
        self.assertEqual(history.lock(2, probe).predictions[0]["full"], 0)
        self.assertEqual(learned.lock(2, probe).predictions[0]["full"], Q(1, 4))
        with self.assertRaises(FrozenInstanceError):
            rows[0].margin = Q()
        with self.assertRaises(FrozenInstanceError):
            ticket._period = 3

    def test_exact_single_batch_and_shared_slope(self):
        rows = (case("a"), case("b", fragility=Q(1)))
        history = History().lock(1, rows).close(2, (Q(1), Q()))
        x, y, z = history.lock(3, (case("x"), case("y", fragility=Q(1)),
                                   case("z", "revert", fragility=Q(1)))).predictions
        self.assertEqual(x, dict(original=0, margin=0, type=Q(1, 4),
                                 full=Q(3, 11), shifted=Q(2, 11)))
        self.assertEqual((y["full"], y["shifted"]), (Q(2, 11), Q(5, 11)))
        self.assertEqual((z["type"], z["full"], z["shifted"]), (0, Q(-1, 11), Q(3, 11)))

    def test_equal_batch_weight_and_unclipped_scores(self):
        first = (case("a", margin=Q(-1)),)
        second = tuple(case(str(i)) for i in range(4))
        history = History().lock(0, first).close(1, (Q(1),))
        history = history.lock(2, ()).close(3, ())
        history = history.lock(4, second).close(5, (Q(-1),) * 4)
        prediction, = history.lock(6, (case("probe", margin=Q(1)),)).predictions
        # One unit of weight per nonempty batch and one unit of ridge penalty.
        self.assertEqual([prediction[k] for k in ("type", "full", "shifted")], [Q(4, 3)] * 3)

    def test_normal_equations_and_left_rotation_across_batches(self):
        first = (case("a", "reject", Q(1, 2)), case("b", "revise", Q(-1, 4), Q(1, 3)),
                 case("c", "reject", Q(), Q(2, 3)))
        second = (case("d", "revert", Q(1, 3), Q(1, 2)), case("e", "revise"),
                  case("f", "reject", Q(), Q(1)), case("g", "revert", Q(1), Q(1, 4)))
        left, right = (Q(1, 4), Q(), Q(-1)), (Q(-1, 2), Q(1), Q(1, 2), Q(1, 4))
        history = History().lock(1, first).close(2, left)
        history = history.lock(3, second).close(4, right)
        kinds = ("reject", "revise", "revert")
        probe = tuple(case(k, k) for k in kinds) + (case("slope", fragility=Q(1)),)
        predictions = history.lock(5, probe).predictions
        # Independently test stationarity of the penalized weighted loss.
        # Features rotate a <- c <- f <- a, b <-> e and d <-> g.
        rows = first + second
        features = tuple(c.fragility for c in rows)
        shifted = (Q(2, 3), Q(), Q(1), Q(1, 4), Q(1, 3), Q(), Q(1, 2))
        weights = (Q(1, 3),) * 3 + (Q(1, 4),) * 4
        for mode, xs in (("type", (Q(),) * 7), ("full", features), ("shifted", shifted)):
            bias = {k: predictions[i][mode] for i, k in enumerate(kinds)}
            beta = predictions[-1][mode] - bias["reject"]
            gradient = bias.copy()
            slope_gradient = beta
            for row, gain, w, x in zip(rows, left + right, weights, xs, strict=True):
                delta = w * (row.margin + bias[row.decision] + beta * x - gain)
                gradient[row.decision] += delta
                slope_gradient += x * delta
            self.assertEqual(list(gradient.values()), [0, 0, 0], mode)
            self.assertEqual(slope_gradient, 0, mode)

    def test_empty_periods_and_unique_keys(self):
        root = History()
        a = case("a")
        with self.assertRaises(ValueError):
            root.lock(1, (a, replace(a, decision="revert")))
        prior = root.lock(1, (a,)).close(2, (Q(1),))
        empty = prior.lock(3, ())
        self.assertEqual(empty.predictions, ())
        following = empty.close(4, ())
        for period in (0, 2, 3, 4):
            with self.assertRaises(ValueError):
                following.lock(period, ())
        with self.assertRaises(ValueError):
            following.lock(5, (a,))
        future = (case("b"),)
        self.assertEqual(prior.lock(3, future).predictions, following.lock(5, future).predictions)

    def test_reject_invalid_cases(self):
        for field, values in (
            ("key", ("", " ", "x\ny", 1)),
            ("decision", ("accept", "REVERT", True, [])),
            ("margin", (1, True, 0.5, Q(-11, 10), Q(11, 10))),
            ("fragility", (0, False, 0.0, Q(-1, 10), Q(11, 10))),
        ):
            for value in values:
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    replace(case("x"), **{field: value})

    def test_reject_invalid_tickets_and_outcomes(self):
        history = History()
        for period in (-1, True, 1.0, Q(1)):
            with self.assertRaises(ValueError):
                history.lock(period, ())
        for cases in ([case("a")], (object(),), None):
            with self.assertRaises(ValueError):
                history.lock(1, cases)
        ticket = history.lock(1, (case("a"),))
        for period in (0, 1, True, 2.0, Q(2)):
            with self.assertRaises(ValueError):
                ticket.close(period, (Q(),))
        for gains in ((), (Q(), Q()), [Q()], (0,), (True,), (1.0,), (Q(2),), (Q(-2),)):
            with self.assertRaises(ValueError):
                ticket.close(2, gains)
