"""Synthetic checks of bounded return programs and ordered calibration."""
from dataclasses import FrozenInstanceError
from fractions import Fraction as Q
from itertools import product
import json
from unittest import TestCase

from agent.scientist.evidence_lab.return_policy import Decision, Pending, Prepared, Program, freeze


def program(offer, restore):
    return Program(dict(offer=offer, restore=restore))


def loss(p, hits):
    return sum((p - int(i < hits))**2 for i in range(3))/3


class SyntaxTests(TestCase):
    def test_round_trip_and_immutable_copies(self):
        raw = dict(offer=["ifpos", "x", "r", "y"], restore=["add", "bias", -0.012345])
        rule = Program.parse(json.dumps(raw))
        self.assertEqual(rule, Program(raw))
        self.assertEqual(rule.to_data(), raw)
        raw["offer"][0] = "bad"
        rule.to_data()["restore"].append(1)
        self.assertEqual(rule, program(["ifpos", "x", "r", "y"], ["add", "bias", -0.012345]))
        with self.assertRaises(FrozenInstanceError):
            rule.offer = 1

    def test_invalid_keys_variables_numbers_and_operators(self):
        for data in (None, [], {}, {"offer": 1}, {"offer": 0, "restore": 0, "other": 1}):
            with self.assertRaises(ValueError):
                Program(data)
        for invalid in ("q", "t", "b", "d", "n", "m", "bias", "rate", "miss", "wrong"):
            with self.assertRaises(ValueError):
                program(invalid, 0)
        for invalid in ("z", "trial_delta", "u", "restore", True, None, 9, -8.000001,
                        0.0000001, float("nan"), Q(1, 2), {}, [], ["abs"], ["ifpos", 1, 2],
                        ["mul", 1, 2, 3], ["pow", 1, 2], ("abs", 1), [0, 1]):
            with self.assertRaises(ValueError):
                program(0, invalid)
        for text in ('{"offer":0,"restore":0,"offer":1}', "", " "*8001,
                     '{"offer":1.000000000000000001,"restore":0}',
                     '{"offer":1e-7,"restore":0}', '{"offer":Infinity,"restore":0}'):
            with self.assertRaises(ValueError):
                Program.parse(text)

    def test_node_and_depth_limits_per_expression(self):
        def tree(n):
            return 1 if n == 1 else ["add", tree(n//2), tree(n-n//2)]
        full = ["abs", tree(24)]
        self.assertEqual(program(full, full).to_data()["offer"], full)
        with self.assertRaises(ValueError):
            program(0, tree(25))
        deep = 1
        for _ in range(7):
            deep = ["abs", deep]
        program(deep, deep)
        with self.assertRaises(ValueError):
            program(["abs", deep], 0)

    def test_operator_clipping_and_division_boundary(self):
        for expression, value in ((["add", ["mul", 8, 8], -1], 31),
                                  (["div", 8, ["div", 0.000001, 2]], 0),
                                  (["div", 1, -0.000001], -32),
                                  (["ifpos", 0, 1, ["abs", -8]], 8),
                                  (["min", 3, ["max", -2, -8]], -2)):
            score = freeze(program(0, expression), ()).begin(0, 0).screen(2).score
            self.assertIs(type(score), Q)
            self.assertEqual(score, value)


class ForecastTests(TestCase):
    def test_round_half_up_clamp_and_brier_tie(self):
        for raw, units in ((-8, 0), (0, 0), (0.037499, 4), (0.0375, 5),
                           (0.037501, 5), (0.999999, 120), (8, 120)):
            pending = freeze(program(raw, 0), ()).begin(0, 0)
            self.assertEqual(pending.q, Q(units, 120))
        pending = freeze(program(0.542, 0), ()).begin(0, 0)
        self.assertNotEqual(pending.c, pending.q)
        self.assertEqual(loss(pending.c, 1), loss(pending.q, 1))
        decision = pending.screen(1)
        self.assertEqual(decision.b, pending.c)
        self.assertFalse(decision.restore)
        self.assertEqual(decision.prediction, pending.c)

    def test_every_prefix_and_screen_against_direct_losses(self):
        for fixed in ("own", "recent", "shrink"):
            state = freeze(program(["sub", "y", ["mul", 0.125, "x"]], "d"), (), fixed=fixed)
            for x, y, t in product(range(4), repeat=3):
                pending = state.begin(x, y)
                r, c = Q(x+1, 5), Q(x+y+1, 8)
                # This particular offer is already exactly representable in 120ths.
                q = {"own": max(Q(), Q(y, 3)-Q(x, 24)), "recent": Q(y+1, 5),
                     "shrink": Q(x+y+2, 10)}[fixed]
                self.assertEqual((pending.r, pending.c, pending.q), (r, c, q))
                self.assertEqual((q*120).denominator, 1)
                b = min((c, q), key=lambda p: loss(p, t))
                d = loss(b, t) - loss(r, t)
                answer = pending.screen(t)
                self.assertEqual(answer, Decision(b, d, d, d > 0, r if d > 0 else b))
                for number in (pending.r, pending.c, pending.q, answer.b, answer.d,
                               answer.score, answer.prediction):
                    self.assertIs(type(number), Q)

    def test_sign_matching_and_zero_history(self):
        # q=r, so a tie on a screen where q is chosen has d=0.
        state = freeze(program("r", "n"), ((0, 0, 3, 0), (0, 0, 0, 3)))
        zero = state.begin(0, 0).screen(3)
        negative = state.begin(0, 0).screen(0)
        self.assertEqual(zero.d, 0)
        self.assertLess(negative.d, 0)
        self.assertEqual((zero.score, negative.score), (2, 2))
        for field in ("n", "m", "bias", "rate", "miss", "wrong"):
            state = freeze(program(1, field), ((0, 0, 0, 0),))
            self.assertGreater(state.begin(0, 0).screen(1).d, 0)
            self.assertEqual(state.begin(0, 0).screen(1).score, 0)
        self.assertEqual(freeze(program(1, "n"), ((0, 0, 1, 3),)*32).begin(0, 0).screen(1).score, 32)

    def test_costs_use_the_actual_prior_action_and_all_matches(self):
        bad, good = (0, 0, 1, 0), (0, 0, 1, 3)
        r, b = Q(1, 5), Q(1, 8)
        g_bad = loss(b, 0) - loss(r, 0)
        g_good = loss(b, 3) - loss(r, 3)
        wrong = program(1, ["ifpos", "n", "wrong", 1])
        # The first row restores. Only an initial error triggers the next restore.
        self.assertEqual(freeze(wrong, (bad, good)).begin(0, 0).screen(1).score, -g_bad/2)
        self.assertEqual(freeze(wrong, (good, bad)).begin(0, 0).screen(1).score, 0)
        # Miss the first opportunity, then act on the second. Both enter n.
        missed = freeze(program(1, "miss"), (good, good))
        self.assertEqual(missed.begin(0, 0).screen(1).score, g_good/2)

    def test_no_target_feedback_and_frozen_objects(self):
        state = freeze(program("c", "rate"), ((0, 0, 1, 2),))
        pending = state.begin(1, 3)
        answer = pending.screen(2)
        self.assertIsInstance(state, Prepared)
        self.assertIsInstance(pending, Pending)
        state.begin(2, 0).screen(3)
        self.assertEqual(state.begin(1, 3).screen(2), answer)
        with self.assertRaises(TypeError):
            state.begin(1, 3, 2)
        with self.assertRaises(TypeError):
            pending.screen(2, 3)
        with self.assertRaises(FrozenInstanceError):
            state._fixed = "recent"
        with self.assertRaises(FrozenInstanceError):
            pending.q = Q()
        with self.assertRaises(FrozenInstanceError):
            answer.restore = True

    def test_invalid_counts_support_and_controls(self):
        rule = program(0, 1)
        for support in (None, [], ([0, 1, 2, 3],), ((0, 1, 2),), ((0, 1, 2, 3),)*33):
            with self.assertRaises(ValueError):
                freeze(rule, support)
        for bad in (-1, 4, True, 1.0, Q(1), "1", None):
            state = freeze(rule, ())
            for j in range(4):
                with self.assertRaises(ValueError):
                    freeze(rule, ((0,)*j + (bad,) + (0,)*(3-j),))
            with self.assertRaises(ValueError):
                state.begin(bad, 1)
            with self.assertRaises(ValueError):
                state.begin(1, bad)
            with self.assertRaises(ValueError):
                state.begin(0, 0).screen(bad)
        with self.assertRaises(ValueError):
            freeze(rule.to_data(), ())
        with self.assertRaises(ValueError):
            freeze(rule, (), fixed="other")


class FeatureReplayTests(TestCase):
    def test_all_features_against_independent_ledger(self):
        rows = ((0, 2, 3, 0), (1, 3, 0, 3), (2, 1, 2, 2), (3, 0, 1, 0),
                (1, 0, 3, 1), (3, 2, 0, 1), (2, 2, 1, 3), (0, 1, 2, 1))
        fields = ("x", "y", "r", "c", "q", "t", "b", "d", "n", "m", "bias", "rate", "miss", "wrong")
        for mode, field in product(("own", "recent", "shrink"), fields):
            prior = []
            for i, (x, y, t, z) in enumerate(rows):
                r, c = Q(x+1, 5), Q(x+y+1, 8)
                q = {"own": Q(y, 3), "recent": Q(y+1, 5), "shrink": Q(x+y+2, 10)}[mode]
                b = min((c, q), key=lambda p: loss(p, t))
                d = loss(b, t) - loss(r, t)
                matched = [item for item in prior if (item["d"] > 0) == (d > 0)]
                values = dict(x=Q(x, 3), y=Q(y, 3), r=r, c=c, q=q, t=Q(t, 3), b=b, d=d,
                              n=Q(len(matched)))
                for key in ("m", "bias", "rate", "miss", "wrong"):
                    values[key] = sum((item[key] for item in matched), Q()) / max(1, len(matched))
                expected = values[field]
                state = freeze(program("y", field), rows[:i], fixed=mode)
                answer = state.begin(x, y).screen(t)
                self.assertEqual(answer.score, expected, (mode, field, i))
                self.assertIs(answer.restore, expected > 0)
                g = loss(b, z) - loss(r, z)
                prior.append(dict(d=d, m=g, bias=g-d, rate=Q(z, 3),
                                  miss=max(Q(), g) if expected <= 0 else Q(),
                                  wrong=max(Q(), -g) if expected > 0 else Q()))
