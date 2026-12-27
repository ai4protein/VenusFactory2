"""Synthetic tests of the independent live-revision interpreter."""

from fractions import Fraction as Q
from itertools import product
import unittest

if __package__:
    from . import second_gate as gate
else:
    import second_gate as gate


FIXED = {"entry": "u", "keep": "u"}


class GateTests(unittest.TestCase):
    def test_complete_scores_and_forced_vote_on_empty_history(self):
        signals = (Q(2), Q(2), Q(1))
        self.assertEqual(gate.decide({"entry": 0, "keep": 0}, (), *signals), (False, False))
        self.assertEqual(gate.decide({"entry": -0.1, "keep": 1}, (), *signals), (False, True))
        self.assertEqual(gate.decide({"entry": 1, "keep": -1}, (), Q(), Q(), Q()), (True, False))
        for v in ("n", "rate", "avg", "mag", "under", "over", "last"):
            self.assertEqual(gate.decide({"entry": v, "keep": v}, (), *signals), (False, False))
        self.assertEqual(gate._features(Q(1), Q(2), [])["d"], Q(2, 3))
        self.assertEqual(gate._features(Q(1), Q(2), [])["u"], Q(1, 3))

    def test_prior_preserves_both_strict_signs(self):
        history = ((False, False, True, Q(1), Q(-7)), (True, True, False, Q(-2), Q(8)))
        for x, y, b in product(map(Q, range(-2, 3)), repeat=3):
            self.assertEqual(gate.decide(FIXED, history, x, y, b), (x+y > 0, x+y+b > 0))

    def test_fix_missed_profitable_trial_uses_sealed_forced_keep(self):
        signals = (Q(-1), Q(-1), Q(3))
        program = {"entry": ["add", "u", "under"], "keep": "u"}
        self.assertEqual(gate.decide(program, (), *signals), (False, True))
        def history(held):
            return ((False, False, held, Q(2), Q(6)),)
        self.assertEqual(gate.decide(program, history(True), *signals), (True, True))
        # The audit is ignored in the old entry value when it would not have been kept.
        self.assertEqual(gate.decide(program, history(False), *signals), (False, True))

    def test_fix_harmful_acceptance(self):
        signals = (Q(1), Q(1), Q(1))
        program = {"entry": "u", "keep": ["sub", "u", "over"]}
        history = ((True, True, True, Q(1), Q(-5)),)
        self.assertEqual(gate.decide(program, (), *signals), (True, True))
        self.assertEqual(gate.decide(program, history, *signals), (True, False))

    def test_fix_premature_withdrawal(self):
        signals = (Q(1), Q(1), Q(-3))
        program = {"entry": "u", "keep": ["add", "u", "under"]}
        history = ((True, True, False, Q(-1), Q(3)),)
        self.assertEqual(gate.decide(program, (), *signals), (True, False))
        self.assertEqual(gate.decide(program, history, *signals), (True, True))

    def test_strata_and_zero_trial(self):
        rows = ((False, False, True, Q(1), Q(-2)),
                (True, False, False, Q(2), Q(4)),
                (True, True, True, Q(), Q(-3)))
        program = {"entry": ["sub", "n", 1], "keep": "last"}
        self.assertEqual(gate.decide(program, rows, Q(1), Q(), Q(1)), (True, True))
        self.assertEqual(gate.decide(program, rows, Q(1), Q(), Q()), (True, False))
        self.assertEqual(gate.decide(program, rows, Q(1), Q(-1), Q(1)), (False, False))
        self.assertEqual(gate.decide({"entry": "last", "keep": "n"}, rows,
                                    Q(1), Q(), Q(-1)), (False, True))

    def test_environment_exact_scale_and_zero_mass(self):
        # (|u| + spread + 2 + 3 + 1) / (3 + 1) = 3.
        values = gate._features(Q(-4), Q(2), [(Q(2), False), (Q(-3), True), (Q(1), True)])
        self.assertEqual(values, dict(u=Q(-4,3), d=Q(2,3), n=Q(3), avg=Q(), mag=Q(2,3),
                                      under=Q(2,9), over=Q(1,3), rate=Q(2,3), last=Q(1,3)))
        zeros = gate._features(Q(), Q(), [(Q(), False), (Q(), True)])
        self.assertEqual(zeros["n"], 2)
        self.assertEqual(zeros["rate"], Q(1, 2))
        self.assertTrue(all(zeros[k] == 0 for k in zeros if k not in ("n", "rate")))

    def test_caps_apply_after_scaling_before_means(self):
        rows = [(Q(), False)]*39 + [(Q(-9), True)]
        stats = gate._features(Q(), Q(), rows)
        self.assertEqual((stats["n"], stats["last"], stats["over"]), (32, -8, Q(1,5)))
        self.assertEqual((stats["rate"], stats["mag"]), (Q(1,40), Q(1,5)))
        self.assertEqual(gate._features(Q(9), Q(), [(Q(), True)]*12)["u"], 8)
        self.assertEqual(gate._features(Q(), Q(1), [(Q(), True)]*12)["d"], 8)

    def test_expression_language_and_validation(self):
        program = {"entry": ["ifpos", ["div", 1, 0], 1, ["sub", ["mul", 8, 8],
                                                          ["mul", 8, 4]]],
                   "keep": ["div", 1, 0.000001]}
        self.assertEqual(gate.decide(program, (), Q(1), Q(1), Q(1)), (False, True))
        for tree in (["ifpos", 1, 1, "unknown"], True, 1e-7, ["mul", 1], ["pow", 2, 3]):
            with self.assertRaises(ValueError):
                gate.decide({"entry": tree, "keep": 0}, (), Q(), Q(), Q())
        for rows in ([], ((1, False, True, Q(), Q()),), ((True, True, False, 1., Q()),)):
            with self.assertRaises(ValueError):
                gate.decide(FIXED, rows, Q(), Q(), Q())


if __name__ == "__main__":
    unittest.main()
