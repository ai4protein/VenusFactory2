"""No deployment imports or learned parameters. The panels are fabricated."""
from dataclasses import FrozenInstanceError
from itertools import product
import unittest

from agent.scientist.evidence_lab import audit_policy as p
from agent.scientist.evidence_lab import review_authority as x


def rule(**changes):
    return p.Rule.parse(p.START | changes)


def item(**changes):
    data = dict(turn=3, now=(1, 2, 1), prior=(610, 700, 390), overlap=(2, 1, 0),
                history=((1, 2, 1), (2, 0, 2)))
    return x.Offer(**(data | changes))


class Information(unittest.TestCase):
    def test_only_past_observations(self):
        obj = item()
        for row in obj.features().values():
            self.assertEqual(set(row), set(p.VIEW) - {"m", "n"})
            self.assertTrue(all(type(v) is int and abs(v) <= 1000 for v in row.values()))
        self.assertEqual(obj.features()[1]["x"], -250)
        self.assertEqual(obj.features()[1]["h"], 500)
        self.assertEqual(obj.features()[1]["d"], 500)
        self.assertEqual(obj.features()[1]["f"], 450)
        self.assertEqual(obj.features()[2]["f"], -1000)
        self.assertEqual(obj.features()[1]["o"], 0)
        self.assertEqual(obj.features()[2]["o"], 500)
        self.assertEqual(obj.features()[2]["r"], 1000)

    def test_separate_empty_state(self):
        blank = item(history=()).features()
        self.assertEqual([blank[1][k] for k in "xhdq"], [0, 0, 0, 0])
        self.assertEqual(blank[1]["g"], 500)
        self.assertEqual(blank[1]["t"], 500)

    def test_input_checks(self):
        for edits in (dict(turn=0), dict(turn=True), dict(prior=(0, 2, 1001)),
                      dict(history=((0, 0, 0),)), dict(history=((0, 1, 0),) * 3),
                      dict(now=(1, 2, None)), dict(overlap=(2, 2, 1)), dict(overlap=(0, 0, 0)),
                      dict(now=(True, 2, 1)), dict(prior=[1, 2, 3]), dict(now=(-1, 0, 0))):
            with self.subTest(edits):
                self.assertRaises(ValueError, item, **edits)

    def test_no_legal_alternative(self):
        obj = item(turn=1, now=(0, None, None), prior=(1, None, None), overlap=(2, None, None), history=())
        self.assertEqual(obj.features(), {})
        self.assertEqual(p.choose(rule(), obj.features(), (0, 0)), 0)
        self.assertEqual(x.learner_step(rule(), {}, (200, -300), x.Closed(1, 0, obj.now)), (200, -300))

    def test_return_without_offer(self):
        obj = item(now=(0, None, 2), prior=(1, None, 0), overlap=(2, None, 0), history=())
        self.assertEqual(list(obj.features()), [2])
        self.assertEqual(p.choose(rule(), obj.features(), (0, 0)), 2)

    def test_no_injected_state(self):
        view = item().features()
        view[1]["m"] = 33
        self.assertRaises(ValueError, x.learner_step, rule(), view, (0, 0), x.Closed(2, 0, (0, 1, 2)))


class Feedback(unittest.TestCase):
    def test_decision_error_flags(self):
        for values in product(range(3), repeat=3):
            for action in range(3):
                obj = x.Closed(1, action, values)
                self.assertEqual(obj.chosen, values[action])
                self.assertEqual(obj.harmful, values[action] < values[0])
                self.assertEqual(obj.missed, action == 0 and max(values) > values[0])
                self.assertEqual(obj.wrong_return, action == 2 and values[2] < values[0])

    def test_invalid(self):
        for args in ((0, (0, -1, 1)), (1, (0, None, 0)), (True, (0, 1, 0)), (3, (0, 1, 2))):
            self.assertRaises(ValueError, x.Closed, 1, *args)
        self.assertRaises(ValueError, x.Closed, True, 0, (0, 1, 0))
        self.assertRaises(FrozenInstanceError, setattr, x.Closed(1, 0, (2, 1, 1)), "choice", 1)

    def test_missed_and_harmful(self):
        model = rule(update="100e")
        state = (0, 0)
        def advance(q):
            return x.learner_step(model, item().features(), state, q)
        self.assertEqual(advance(x.Closed(1, 0, (1, 2, 0))), (1000, 0))
        self.assertEqual(advance(x.Closed(1, 1, (1, 0, 2))), (-1000, 1000))
        self.assertEqual(advance(x.Closed(1, 2, (1, 2, 0))), (1000, -1000))

    def test_return_compares_to_action(self):
        self.assertFalse(x.Closed(3, 2, (0, 2, 1)).wrong_return)
        self.assertTrue(x.Closed(3, 2, (2, 2, 1)).wrong_return)


class Succession(unittest.TestCase):
    def setUp(self):
        self.active = (x.Closed(1, 0, (0, 1, None)), x.Closed(2, 2, (2, 2, 0)))
        self.good = (x.Closed(1, 1, (0, 1, None)), x.Closed(2, 0, (2, 2, 0)))

    def test_shadow(self):
        features = x.comparison(self.active, self.good, return_to=False, rival=True)
        self.assertEqual(set(features), set(p.PROBE))
        self.assertEqual(features, dict(t=1000, x=750, h=1000, d=0, u=500, v=500, w=500, z=1000,
                                        i=400, r=0, c=1000))

    def test_choices(self):
        model = rule(probe="100x")
        self.assertEqual(x.succession(model, self.active, self.good, None), 1)
        self.assertEqual(x.succession(model, self.good, self.active, None), 0)
        self.assertEqual(x.succession(model, self.active, None, self.good), 2)
        self.assertEqual(x.succession(model, self.active, None, None), 0)

    def test_ties_and_return_costs(self):
        self.assertEqual(x.succession(rule(probe="100t"), self.active, self.good, self.good), 1)
        self.assertEqual(x.succession(rule(probe="0"), self.active, self.good, self.good), 0)
        self.assertEqual(x.succession(rule(probe="100x 1r"), self.active, self.good, self.good), 2)

    def test_mismatched_shadow_panel(self):
        for cases in ((), self.active[:1], self.active[::-1], (self.good[0], self.good[0]),
                      (self.good[0], x.Closed(2, 1, (2, 1, 0))), (self.good[0], x.Closed(3, 0, (2, 2, 0)))):
            self.assertRaises(ValueError, x.succession, rule(), self.active, cases, None)

    def test_no_current_or_sixth_round(self):
        for k in (0, 6):
            tape = tuple(x.Closed(t, 0, (0, 0, 0)) for t in range(k))
            self.assertRaises(ValueError, x.succession, rule(), tape, None, None)


if __name__ == "__main__":
    unittest.main()
