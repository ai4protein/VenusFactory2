"""Synthetic checks of the supervisor's public, exact-rational decision stages."""
from fractions import Fraction as F
import unittest

from learning import State


def columns(*rows):
    """A missing path is distinct from an observed zero in any column."""
    rows = rows + (None,) * (4 - len(rows))
    early = tuple(None if r is None else (F(r[0]), F(r[1])) for r in rows)
    trial = tuple(None if r is None else F(r[2]) for r in rows)
    final = tuple(None if r is None else F(r[3]) for r in rows)
    return early, trial, final


def complete(state, *rows):
    early, trial, final = columns(*rows)
    return state.begin(early).trial(trial).finish(final)


def decision(state, *rows):
    early, trial, _ = columns(*rows)
    return state.begin(early).trial(trial)


class SupervisorLearning(unittest.TestCase):
    def test_exact_thresholds_and_no_current_terminal(self):
        epsilon = F(1, 10**100)
        rows = ((1, -1, 9, -5), (1, -1+epsilon, -epsilon, 2),
                (1, -1+epsilon, -epsilon/2, -8), (1, -1-epsilon, 0, 4))
        early, trial, _ = columns(*rows)
        for policy in ("fixed", "joint", "entry", "continuation", "rotated", "last"):
            with self.subTest(policy=policy):
                start = State(policy).begin(early)
                self.assertEqual(start.admit, (False, True, True, False))
                self.assertTrue(all(type(x) is bool for x in start.admit))
                votes = start.trial(trial)
                self.assertEqual(votes.forced, (True, False, True, False))
                self.assertTrue(all(type(x) is bool for x in votes.forced))
                self.assertEqual(votes.actions, ("R", "W", "A", "R"))

    def test_fixed_and_constant_controls(self):
        rows = ((-2, 0, 3, 8), (1, 0, -4, 2), None, (2, 1, 0, -100))
        for name, actions, forced in (
            ("fixed", ("R", "W", None, "A"), (True, False, None, True)),
            ("accept", ("A", "A", None, "A"), (True, True, None, True)),
            ("withdraw", ("W", "W", None, "W"), (False, False, None, False)),
            ("refuse", ("R", "R", None, "R"), (False, False, None, False)),
        ):
            with self.subTest(policy=name):
                state = State(name)
                for _ in range(3):
                    votes = decision(state, *rows)
                    self.assertEqual(votes.actions, actions)
                    self.assertEqual(votes.forced, forced)
                    state = complete(state, *rows)

    def test_harmful_acceptance_and_stage_ablation(self):
        # A loses two units. Entry and continuation can learn independently.
        bad = (2, 0, 1, -5)
        for policy, action, forced in (("joint", "R", False), ("entry", "R", True),
                                       ("continuation", "W", False), ("fixed", "A", True)):
            state = State(policy)
            self.assertEqual(decision(state, bad).actions[0], "A")
            current = decision(complete(state, bad), bad)
            with self.subTest(policy=policy):
                self.assertEqual(current.actions[0], action)
                self.assertIs(current.forced[0], forced)

    def test_correcting_refusal_uses_actual_forced_continuation(self):
        start = State("joint")
        refused = (-1, 0, 2, 4)
        self.assertEqual(decision(start, refused).actions[0], "R")
        corrected = complete(start, refused)
        self.assertEqual(decision(corrected, refused).actions[0], "A")
        # The large positive C is unavailable under this offer's forced W.
        rejected = (-1, 0, -2, 100)
        self.assertIs(decision(start, rejected).forced[0], False)
        replay = decision(complete(start, rejected), rejected)
        self.assertEqual(replay.actions[0], "R")
        self.assertIs(replay.forced[0], True)

    def test_premature_withdrawal_and_protective_withdrawal(self):
        # A withdrawal earns -1. Its C can help the continuation predictor,
        # but the entry update must retain the original -1 under either sign.
        start = State("joint")
        old = (1, 0, -2, 4)
        self.assertEqual(decision(start, old).actions[0], "W")
        next_rows = ((3, 0, -4, 0), (2, 0, -1, 0))
        missed = decision(complete(start, old), *next_rows)
        protected = decision(complete(start, (1, 0, -2, -4)), *next_rows)
        self.assertEqual(missed.actions[:2], ("A", "R"))
        self.assertEqual(protected.actions[:2], ("W", "R"))

    def test_posterior_boundary_and_sign_cells(self):
        eps = F(1, 10**80)
        history = complete(State("joint"), (1, 0, 2, -1), (-1, 0, 2, 40))
        # C = -1 cancels the continuation prior exactly when x+y+b = 3.
        # b=0 is in the other cell and -1+0 is in the other entry stratum.
        rows = ((2, 0, 1, 0), (2, 0, 1+eps, 0), (2, 0, 0, 0), (-1, 0, 1, 0))
        self.assertEqual(decision(history, *rows).actions, ("W", "A", "A", "A"))
        history = complete(State("entry"), (1, 0, 1, -3), (-1, 0, 2, 40))
        early, _, _ = columns((2, 0, 1, 0), (2, eps, 1, 0), (2, -eps, 1, 0))
        self.assertEqual(history.begin(early).admit, (False, True, False, None))

    def test_all_paths_sealed_before_feedback_and_forks_immutable(self):
        state = State("joint")
        early, b, c = columns(*([(2, 0, 1, -5)] * 4))
        opened = state.begin(early)
        votes = opened.trial(b)
        self.assertEqual(votes.actions, ("A",) * 4)
        loss = votes.finish(c)
        gain = votes.finish((F(5),) * 4)
        self.assertIsInstance(loss, State)
        self.assertIsNot(loss, state)
        self.assertEqual(loss.begin(early).admit, (False,) * 4)
        self.assertEqual(gain.begin(early).admit, (True,) * 4)
        self.assertEqual(state.history, ())
        self.assertEqual(votes.actions, ("A",) * 4)
        self.assertEqual(opened.trial(tuple(-v*4 for v in b)).actions, ("W",) * 4)
        for item, key in ((state, "history"), (loss, "policy"), (opened, "admit"),
                          (votes, "actions"), (votes, "forced")):
            with self.assertRaises((AttributeError, TypeError)):
                setattr(item, key, ())

    def test_missing_does_not_supply_a_zero_or_carry_into_last(self):
        bad = (2, 0, 1, -5)
        target = (3, 0, 1, 0)
        zero = (2, 0, 0, 0)
        state = complete(State("joint"), None, bad)
        self.assertEqual(decision(state, target).actions[0], "R")
        # The generation mean becomes -1 instead of -2 with an observed zero.
        other = complete(State("joint"), zero, bad)
        self.assertNotEqual(decision(other, target).actions[0], "R")
        empty = complete(state)
        self.assertEqual(decision(empty, target).actions[0], "R")
        last = complete(complete(State("last"), bad))
        self.assertEqual(decision(last, target).actions[0], "A")
        self.assertEqual(decision(last).actions, (None,) * 4)

    def test_equal_weight_per_generation_and_no_relabelling(self):
        # The two generation means are +2 and -1 despite one versus three
        # available paths. A per-offer total or per-offer average would lose.
        for policy, final in (("joint", "A"), ("last", "R")):
            state = complete(State(policy), (1, 0, 0, 4))
            state = complete(state, *([(1, 0, 0, -2)] * 3))
            self.assertEqual(decision(state, (F(1, 10), 0, 0, 0)).actions[0], final)
        # G2 was refused with forced W following G1. Its original entry
        # contribution is +1/2, even if a later continuation decision changes.
        for policy, c, action, forced in (("joint", 99, "R", True), ("last", -99, "W", False)):
            state = complete(State(policy), (2, 0, 1, -5))
            g2 = (2, 0, 1, c)
            self.assertIs(decision(state, g2).forced[0], False)
            third = decision(complete(state, g2), g2)
            self.assertEqual(third.actions[0], action)
            self.assertIs(third.forced[0], forced)

    def test_rotation_uses_next_delivered_path_in_early_sign_stratum(self):
        # The unique positive-B member of the positive-entry stratum must
        # receive -6 from the next path, not +5 from the previous one.
        past = ((1, 0, 1, 4), (-1, 0, 1, 40), (1, 0, -3, -6), (1, 0, -2, 5))
        probes = ((1, 0, 1, 0), (-1, 0, 1, 0))
        linked = decision(complete(State("joint"), *past), *probes)
        shifted = decision(complete(State("rotated"), *past), *probes)
        self.assertEqual(linked.forced[:2], (True, True))
        self.assertEqual(shifted.forced[:2], (False, True))
        # Removing a slot preserves rotation among the other deliveries.
        sparse = (past[0], None, past[2], past[1])
        changed = decision(complete(State("rotated"), *sparse), *probes)
        self.assertEqual(changed.forced[:2], (False, True))
        self.assertEqual(changed.actions[0], "R")
        self.assertEqual(decision(complete(State("joint"), *sparse), *probes).actions[0], "A")

    def test_contract_rejects_bad_arity_missing_slots_and_approximate_numbers(self):
        for bad in ("", "unknown", None, 5):
            with self.assertRaises(ValueError):
                State(bad)
        initial = State("joint")
        early, trial, c = columns((1, 0, 1, -3), None, (0, -1, 4, 9))
        opened = initial.begin(early)
        cast = opened.trial(trial)
        for fn, values in ((initial.begin, early), (opened.trial, trial), (cast.finish, c)):
            for wrong in (values[:-1], values + (None,), list(values)):
                with self.assertRaises(ValueError):
                    fn(wrong)
        for invalid in (0, True, 0.5, "1", float("nan")):
            for pair in ((invalid, F(0)), (F(1), invalid)):
                with self.assertRaises(ValueError):
                    initial.begin((pair,) + early[1:])
            for fn, values in ((opened.trial, trial), (cast.finish, c)):
                with self.assertRaises(ValueError):
                    fn((invalid,) + values[1:])
        for signal in ((F(1),), (F(1), F(1), F(1)), [F(1), F(1)]):
            with self.assertRaises(ValueError):
                initial.begin((signal,) + early[1:])
        for fn, values in ((opened.trial, trial), (cast.finish, c)):
            for row in ((None,) + values[1:], (values[0], F(0)) + values[2:]):
                with self.assertRaises(ValueError):
                    fn(row)
