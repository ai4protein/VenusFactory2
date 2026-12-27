"""Synthetic tests of delayed feedback and three successive decisions."""
from dataclasses import FrozenInstanceError, replace
from itertools import product
from random import Random
import unittest

from agent.scientist.evidence_lab.sequential_review import (
    Comparison, Ledger, Policy, Result, Review, _fit,
)


def key(n):
    return Comparison(f"{n:064x}", "e"*64, "f"*64)


def run(ledger, i, a, b, c, d):
    k = key(i)
    state = ledger.start(k, a).observe(k, "trial", b).observe(k, "monitor", c)
    return state.observe(k, "follow_up", d)


SIMPLE = Policy(((1,), (0, 1), (0, 0, 1)), penalty=(0, 0, 0))


class ReviewTests(unittest.TestCase):
    def test_all_paths(self):
        for b, c, d in product(range(-2, 3), repeat=3):
            payoffs = [0, b, b+c, b+c+d]
            for bits in product((False, True), repeat=3):
                scores = (0, b, c)
                cuts = tuple(x - int(ok) for x, ok in zip(scores, bits))
                r = run(Ledger(replace(SIMPLE, cuts=cuts)), 1, 0, b, c, d).completed[0]
                self.assertEqual(bits, r.review.votes)
                reached = list(bits + (False,)).index(False)
                self.assertEqual(r.realized, payoffs[reached])
                self.assertGreaterEqual(min(r.losses.values()), 0)
                self.assertEqual(sum(r.losses.values()), max(payoffs) - payoffs[reached])
                self.assertEqual(r.review.active, key(1).proposal if reached == 3 else key(1).parent)

    def test_prefix_causality(self):
        first = Ledger().start(key(1), 1)
        self.assertEqual(first.current(key(1)).action, "try")
        for b, c, d in product((-5, 0, 5), repeat=3):
            trial = first.observe(key(1), "trial", b)
            review = trial.observe(key(1), "monitor", c)
            final = review.observe(key(1), "follow_up", d).completed[0]
            for t in (first, trial, review):
                vote = t.current(key(1))
                self.assertEqual(t.policy, Policy())
                self.assertEqual(vote.votes, final.review.votes[:len(vote.prefix)])
            self.assertEqual(final.review, review.current(key(1)))

    def test_credit_changes_later_thresholds(self):
        for error, evidence, updated in [
            ("missed_trial", (-1, 1, 1, 1), "retain"),
            ("harmful_trial", (1, -3, -1, -2), "refuse"),
            ("missed_installation", (1, -1, 2, 1), "retain"),
            ("harmful_installation", (1, 5, -3, -1), "withdraw"),
            ("wrong_restore", (1, 2, -1, 5), "retain"),
            ("missed_restore", (1, 2, 1, -5), "restore"),
        ]:
            with self.subTest(error):
                trained = run(Ledger(SIMPLE), 1, *evidence)
                record = trained.completed[0]
                self.assertGreater(record.losses[error], 0)
                again = run(trained, 2, *evidence).completed[1]
                self.assertEqual(again.review.action, updated)
                self.assertGreater(again.realized, record.realized)
                self.assertEqual(sum(again.losses.values()), 0)
                held = run(replace(trained, learn=False), 2, *evidence).completed[1]
                self.assertEqual(held.review.votes, record.review.votes)
                self.assertEqual(held.realized, record.realized)

    def test_calibration_can_harm_new_cases(self):
        history = run(Ledger(SIMPLE), 1, -1, 5, 5, 5)
        fresh = (-1, -5, -5, -5)
        learned = run(history, 2, *fresh).completed[-1]
        frozen = run(replace(history, learn=False), 2, *fresh).completed[-1]
        self.assertLess(learned.realized, frozen.realized)

    def test_shadow_is_not_a_rollback(self):
        result = run(Ledger(SIMPLE), 1, -1, 2, -1, 5).completed[0]
        self.assertEqual(result.review.votes, (False, True, False))
        self.assertEqual(result.review.action, "refuse")
        self.assertEqual(result.losses["wrong_restore"], 0)
        self.assertEqual(result.losses["missed_trial"], 6)
        self.assertEqual(result.realized, 0)

    def test_out_of_order_follows_current_branch(self):
        a, b, c = map(key, (1, 2, 3))
        ledger = Ledger(SIMPLE)
        for k in (a, b):
            ledger = ledger.start(k, -1).observe(k, "trial", 2).observe(k, "monitor", 1)
        second = ledger.observe(b, "follow_up", 3).start(c, -1)
        self.assertEqual(second.current(c).action, "try")
        self.assertEqual(second.current(a).action, "refuse")
        self.assertEqual(second.completed[0].key, b)
        later = replace(second, prior=Policy()).observe(a, "follow_up", -7)
        self.assertEqual(later.current(c), second.current(c))
        self.assertEqual(later.prior, Policy())
        self.assertEqual(later.completed[-1].review.policy, SIMPLE)
        self.assertEqual(later.policy, Policy().calibrate(later.completed[::-1]))
        with self.assertRaises(ValueError):
            later.observe(a, "follow_up", 1)
        with self.assertRaises(ValueError):
            later.start(a, 1)
        with self.assertRaises(FrozenInstanceError):
            later.prior = SIMPLE

    def test_malformed_and_conflicting_cases(self):
        a = key(1)
        state = Ledger().start(a, 1)
        for k, stage, v in ((a, "monitor", 1), (a, "trial", True), (a, "trial", 10**9+1),
                            (key(2), "trial", 1), (replace(a, parent="1"*64), "trial", 1)):
            with self.assertRaises(ValueError):
                state.observe(k, stage, v)
        with self.assertRaises(ValueError):
            state.start(replace(a, proposal="2"*64), 3)
        with self.assertRaises(ValueError):
            replace(a, proposal=a.parent)
        with self.assertRaises(ValueError):
            replace(a, parent="x")
        with self.assertRaises(ValueError):
            Review(a, SIMPLE, (1, 2, 3, 4))
        with self.assertRaises(ValueError):
            Result(state.current(a), 3)
        with self.assertRaises(ValueError):
            SIMPLE.calibrate(state.pending)
        closed = run(Ledger(), 2, 1, 1, 1, 1).completed
        with self.assertRaises(ValueError):
            SIMPLE.calibrate(closed + closed)
        self.assertFalse(state.completed)

    def test_program_limits(self):
        for bad in (dict(weights=((1,), (0, 0), (1, 2, 3))),
                    dict(weights=((1,), (1, 1), (1, 101, 1))),
                    dict(cuts=(0, 0, .1)), dict(weights=((), (1,), (1,))),
                    dict(cuts=[0, 0, 0]), dict(penalty=(0, 1, -1))):
            with self.assertRaises(ValueError):
                Policy(**bad)
        with self.assertRaises(ValueError):
            Ledger(learn=0)
        prior = replace(SIMPLE, penalty=(100, 100, 100))
        self.assertEqual(prior.calibrate(()), prior)
        self.assertEqual(run(Ledger(prior), 1, -1, 3, 3, 3).policy, prior)

    def test_freezing_is_not_resetting(self):
        fitted = run(Ledger(SIMPLE), 1, -1, 1, 1, 1)
        fixed = fitted.revise(SIMPLE, learn=False)
        self.assertEqual(fixed.policy, SIMPLE)
        self.assertNotEqual(fitted.policy, fixed.policy)
        paused = fitted.freeze()
        self.assertEqual(paused.policy, fitted.policy)
        after = run(paused, 2, -1, -8, -8, -8)
        self.assertEqual(after.completed[-1].review.policy, fitted.policy)
        self.assertEqual(after.policy, paused.policy)
        self.assertEqual(after.prior, SIMPLE)
        self.assertNotEqual(after.resume().policy, paused.policy)
        self.assertEqual(after.resume().policy, SIMPLE.calibrate(after.completed))
        self.assertEqual(after.freeze(), after)
        self.assertEqual(fixed.freeze().resume(), fixed)
        new = after.revise(Policy(), learn=True)
        self.assertEqual(new.policy, Policy().calibrate(after.completed))
        self.assertEqual(new.completed, after.completed)
        self.assertIsNone(new.frozen)
        with self.assertRaises(ValueError):
            replace(after, frozen=True)

    def test_stagewise_fit_can_lower_whole_path_payoff(self):
        first = run(Ledger(learn=False), 1, 1, 0, 0, 3)
        history = run(first, 2, -1, 0, 2, -4).completed
        proposal = Policy().propose(history)
        self.assertEqual(proposal.cuts, (0, -2, 1))
        raw = [Result(replace(r.review, policy=proposal), r.follow_up).realized for r in history]
        self.assertEqual(raw, [0, 0])
        self.assertEqual([r.realized for r in history], [3, 0])
        self.assertEqual(Policy().calibrate(history), Policy())

    def test_exact_optimization(self):
        rng = Random(1901)
        for _ in range(500):
            n = rng.randrange(21)
            scores = [rng.randrange(-8, 9) for _ in range(n)]
            values = [rng.randrange(-10, 11) for _ in range(n)]
            initial, scale, penalty = rng.randrange(-9, 10), rng.randrange(1, 5), rng.randrange(5)

            def utility(t):
                gain = sum(v for s, v in zip(scores, values) if s > t)
                return gain*scale - penalty*abs(initial-t), -abs(t-initial), -t

            self.assertEqual(_fit(scores, values, initial, scale, penalty),
                             max(range(-10, 11), key=utility))


if __name__ == "__main__":
    unittest.main()
