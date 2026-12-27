"""Synthetic checks for action-dependent calibration and delayed approval."""
from dataclasses import FrozenInstanceError, replace
from fractions import Fraction as Q
from itertools import product
from unittest import TestCase

from agent.scientist.evidence_lab.calibrated_review import (
    Choice, Observation, Panel, Rule, Series, assess, calibrate, returns, votes,
)


def program(a, k):
    return Rule({"entry": a, "keep": k})


def obs(key, trial=1, audit=1):
    return Observation(key, (Q(1, 2), Q()), Q(trial), Q(audit))


def example(period, t=1, z=1):
    return Panel(period, ((obs(f"s{period}", 0, 1),),), (obs(f"q{period}", t, z),))


ALWAYS = program(1, 1)
NEVER = program(0, 0)


class Memory(TestCase):
    def test_calibrating_hybrid_rebuilds_credit(self):
        old = program("under", 0)
        replacement = program(0, 1)
        p = example(2)
        self.assertFalse(votes(old, p)[0][0].entry)
        self.assertFalse(votes(replacement, p)[0][0].entry)
        hybrid = program("under", 1)
        self.assertEqual(votes(hybrid, p), ((Choice(True, True),),))
        self.assertEqual(votes(hybrid, p, history_rule=old), ((Choice(False, True),),))
        self.assertEqual(votes(hybrid, p, cold=True), ((Choice(False, True),),))
        review = assess(old, replacement, (p,))
        self.assertEqual(review.selected, Choice(False, True))
        self.assertEqual([score.payoff for score in review.alternatives], [(0,), (1,), (0,), (0,)])

    def test_equivalent_to_native_state(self):
        examples = (obs("a", 1, -1), obs("b", 0, 1), obs("c", 1, 0))
        for entry, keep in product(("u", "under", "rate", "last", ["sub","avg","d"]),
                                   ("u", "over", "n", "trial_delta", "prefix_delta")):
            rule = program(entry, keep)
            state = calibrate(rule, examples)
            for t, z in product(range(-1, 2), repeat=2):
                row = obs("new", t, z)
                step = state.begin((row.signals,))
                p = Panel(2, (examples,), (row,))
                self.assertEqual(votes(rule, p)[0][0], Choice(step.admit[0], step.trial((Q(t),)).forced[0]))

    def test_future_blind_and_no_scoring_updates(self):
        rule = program("under", "trial_delta")
        for z in (-1, 0, 1):
            a, b = obs("x", -1, z), obs("y", 1, -z)
            p = Panel(1, ((obs("support", 0, 0),),), (a,b))
            self.assertEqual(votes(rule, p)[0], (Choice(False,False),Choice(False,True)))
            self.assertEqual(votes(rule, replace(p, targets=(b,a)))[0], votes(rule, p)[0][::-1])

    def test_forced_and_path(self):
        for a,k in product((True,False),repeat=2):
            for t,z in product(range(-1,2),repeat=2):
                actual, forced = returns(Choice(a,k), obs("x",t,z))
                self.assertEqual((actual,forced), (Q(a*(t+k*z),2),k*z))

    def test_invalid(self):
        p = example(1)
        with self.assertRaises(ValueError):
            replace(p, targets=p.support[0])
        with self.assertRaises(ValueError):
            replace(p, support=((),))
        with self.assertRaises(ValueError):
            votes(NEVER, p, cold=True, history_rule=ALWAYS)
        with self.assertRaises(ValueError):
            assess(NEVER, ALWAYS, (p, replace(p, period=2)))
        with self.assertRaises(ValueError):
            calibrate(ALWAYS, (obs("one"), obs("one")))


class DelayedApproval(TestCase):
    def test_reject_on_unhelpful_evidence(self):
        start = Series(NEVER)
        candidate = start.submit(ALWAYS, example(1))
        accepted = candidate.resolve(example(2))
        refused = candidate.resolve(example(2,-1,-1))
        self.assertEqual(accepted.active, ALWAYS)
        self.assertEqual(refused.receipts[-1].decision, "reject")
        self.assertEqual(start.active, NEVER)
        with self.assertRaises(FrozenInstanceError):
            start.active = ALWAYS

    def test_reversal_consumes_opportunity(self):
        adopted = Series(NEVER).submit(ALWAYS, example(1)).resolve(example(2))
        pending = adopted.submit(program("avg",1),example(3))
        back = pending.resolve(example(4,-1,-1))
        event = back.receipts[-1]
        self.assertEqual(event.decision,"revert")
        self.assertEqual(back.active,program(0,1))
        self.assertEqual(event.submitted,pending.rule)
        self.assertIsNone(event.challenge)
        self.assertEqual(back.previous,NEVER)
        self.assertEqual(event.reversal.n,1)

    def test_incomplete_reversion(self):
        first = Series(NEVER).submit(ALWAYS,example(1)).resolve(example(2))
        second = first.submit(ALWAYS,example(3)).resolve(example(4,1,-1))
        self.assertEqual(second.active, program(1,0))
        self.assertEqual(second.previous,NEVER)
        last = second.submit(ALWAYS,example(5)).resolve(example(6,-1,-1))
        self.assertEqual(last.active,NEVER)
        self.assertIsNone(last.previous)

    def test_reversal_uses_all_subsequent_panels(self):
        first = Series(NEVER).submit(ALWAYS, example(1)).resolve(example(2))
        good = first.submit(ALWAYS, example(3)).resolve(example(4))
        mixed = good.submit(ALWAYS, example(5)).resolve(example(6,-1,-1))
        self.assertEqual(mixed.active, ALWAYS)
        self.assertEqual(mixed.receipts[-1].reversal.n, 2)
        bad = mixed.submit(ALWAYS, example(7)).resolve(example(8,-1,-1))
        self.assertEqual(bad.receipts[-1].reversal.n, 3)
        self.assertEqual(bad.receipts[-1].decision, "revert")
        self.assertIsNone(bad.receipts[-1].challenge)
        self.assertEqual(bad.active, program(0,1))

    def test_forced_choices_do_not_depend_on_admission(self):
        support = (obs("s1",1,-1), obs("s2",1,1), obs("s3",-1,1))
        p = Panel(1, (support,), (obs("t",-1,1), obs("u",1,-1)))
        for keep in ("under","over","rate",["add","avg","last"],"trial_delta"):
            admitted = votes(program(1,keep),p)[0]
            refused = votes(program(0,keep),p)[0]
            self.assertTrue(all(a.entry and not b.entry and a.keep==b.keep
                                for a,b in zip(admitted,refused,strict=True)))

    def test_lineage_guards(self):
        start = Series(NEVER)
        s = start.submit(ALWAYS, example(1))
        for p in (example(1), replace(example(1), period=2)):
            with self.assertRaises(ValueError):
                s.resolve(p)
        done = s.resolve(example(2))
        for p in (example(2),replace(example(2),period=3),replace(example(1),period=4)):
            with self.assertRaises(ValueError):
                done.submit(NEVER,p)
            with self.assertRaises(ValueError):
                done.evaluate(NEVER,p)
        self.assertEqual(done.evaluate(ALWAYS,example(3)), votes(ALWAYS,example(3)))
