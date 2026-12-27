"""Behavioral tests for bounded first-choice rule updates."""
from fractions import Fraction as Q
from itertools import product
from unittest import TestCase
from unittest.mock import patch

from agent.scientist.evidence_lab import offline_replay as lang
from agent.scientist.evidence_lab.paired_review import Observation, Supervisor, matched_batch
from agent.scientist.evidence_lab.signed_review import REFERENCE, SIGNS, _propose as propose, _compile, _votes, Series


def paper(k, s, t, z):
    return Observation(k, (Q(max(s, 0)), Q(min(0, s))), Q(t), Q(z))


def approve(pending, examples):
    tick = pending.submitted
    return pending.resolve(examples, opened=tick + 1, closed=tick + 2, before=tick + 3)


class Language(TestCase):
    def test_visibility(self):
        for key in ("prefix_delta", "trial_delta"):
            with self.assertRaises(ValueError):
                lang.Rule(dict(entry=["ifpos", 1, 1, key], keep=1))
        with self.assertRaises(ValueError):
            lang.Rule(dict(entry=1, keep="audit_delta"))
        rule = lang.Rule.parse('{"entry":0,"keep":["sub","trial_delta","prefix_delta"]}')
        step = lang.State(rule).begin(((Q(1), Q(0)),))
        self.assertEqual(step.trial((Q(1),)).forced, (True,))
        self.assertEqual(step.trial((Q(0),)).forced, (False,))
        self.assertEqual(step.trial((Q(1),)).actions, ("R",))

    def test_identifiability(self):
        legacy, extended, admission = set(), set(), set()
        with patch.object(lang, "_evaluate", return_value=1) as visitor:
            for a, b in product((0, 1), repeat=2):
                step = lang.State(REFERENCE).begin(((Q(a), Q(-b)),))
                fields = visitor.call_args.args[1]
                self.assertEqual(set(fields), set(lang._NAMES))
                admission.add(tuple(fields.values()))
                for t in SIGNS:
                    step.trial((Q(t),))
                    fields = visitor.call_args.args[1]
                    self.assertEqual(set(fields), set(lang._NAMES + lang._KEEP_ONLY))
                    legacy.add(tuple(fields[k] for k in lang._NAMES))
                    extended.add(tuple(fields.values()))
        self.assertEqual((len(admission), len(legacy), len(extended)), (4, 10, 12))

    def test_all_votes(self):
        for a, b, t in product((0, 1), (0, 1), SIGNS):
            x = ((Q(a), Q(-b)),)
            original = lang.State().begin(x)
            self.assertEqual(original.admit, (a > b,))
            self.assertEqual(original.trial((Q(t),)).forced, (a - b + t > 0,))
            reference = lang.State(REFERENCE).begin(x)
            self.assertEqual(reference.admit, (a > b,))
            self.assertEqual(reference.trial((Q(t),)).forced, (t >= 0,))

    def test_all_retention_tables(self):
        entry = {-1: True, 0: False, 1: True}
        for bits in product((False, True), repeat=9):
            keep = dict(zip(product(SIGNS, repeat=2), bits))
            rule = _compile(entry, keep)
            self.assertEqual(_votes(rule), (entry, keep))

    def test_audit_blind(self):
        for s, t in product(SIGNS, repeat=2):
            rows = tuple(paper(str(z), s, t, z) for z in SIGNS)
            cases = matched_batch(REFERENCE, lang.START, rows, closed=5).cases
            self.assertEqual(len({(c.current, c.proposed) for c in cases}), 1)


class Learning(TestCase):
    def setUp(self):
        self.base = Supervisor(REFERENCE)

    def test_missed_entry_harmful_entry_and_both_retention_errors(self):
        examples = (paper("a", -1, 1, 1), paper("b", 1, -1, 0),
                    paper("c", 0, -1, 1), paper("d", 0, 0, -1))
        pending = propose(self.base, examples, submitted=1)
        entry, keep = _votes(pending.proposal)
        self.assertTrue(entry[-1])
        self.assertFalse(entry[1])
        self.assertTrue(keep[0, -1])
        self.assertFalse(keep[0, 0])
        self.assertEqual(self.base.active, REFERENCE)
        frozen = propose(self.base, examples, submitted=1, freeze_keep=True)
        self.assertEqual(frozen.proposal.keep, REFERENCE.keep)

    def test_backward_order_power(self):
        data = (paper("a", 0, 0, -1), paper("b", 0, 1, 0))
        adaptive = propose(self.base, data, submitted=0)
        frozen = propose(self.base, data, submitted=0, freeze_keep=True)
        self.assertTrue(_votes(adaptive.proposal)[0][0])
        self.assertFalse(_votes(frozen.proposal)[0][0])

    def test_reject_and_revert(self):
        training = (paper("a", -1, 1, 1),)
        pending = propose(self.base, training, submitted=1)
        approved = approve(pending, (paper("b", -1, 1, 1),))
        refused = approve(pending, (paper("b", -1, -1, -1),))
        self.assertEqual(approved.trace[0].decision, "revise")
        self.assertEqual(refused.trace[0].decision, "reject")
        following = propose(approved, training + (paper("c", 0, 1, 1),), submitted=5)
        restored = approve(following, (paper("d", -1, -1, -1),))
        self.assertEqual(restored.trace[1].decision, "revert")
        self.assertEqual(restored.active, REFERENCE)
        self.assertEqual(restored.trace[1].submitted, following.proposal)

    def test_tie_parent(self):
        training = (paper("a", 1, 0, 1), paper("b", 1, 0, -1))
        self.assertEqual(propose(self.base, training, submitted=0).proposal, REFERENCE)

    def test_data_guards(self):
        item = paper("a", 0, 1, 1)
        for rows in ([], (), (None,), (item, item), (paper("b", 0, Q(1, 2), 1),),
                     (Observation("x", (Q(-1), Q(1)), Q(), Q()),)):
            with self.assertRaises(ValueError):
                propose(self.base, rows, submitted=0)
        pending = propose(self.base, (item,), submitted=1)
        with self.assertRaises(ValueError):
            approve(pending, (item,))
        other = paper("b", 0, 1, 1)
        approved = approve(pending, (other,))
        for rows in ((paper("c", 0, 0, 0),), (item, other)):
            with self.assertRaises(ValueError):
                propose(approved, rows, submitted=4)

    def test_sealed_training_rows(self):
        initial = Series()
        a = paper("a", 0, 1, 1)
        b = paper("b", 1, 1, 1)
        sealed = initial.offer((a,), submitted=0)
        for review in ((paper("r", 1, Q(1, 2), 1),), (a,), ()):
            with self.assertRaises(ValueError):
                sealed.resolve(review, opened=1, closed=2, before=3)
        after = sealed.resolve((b,), opened=1, closed=2, before=3)
        self.assertEqual(initial.training, ())
        for fresh in ((paper("a", 0, -1, 1),), (b,), ()):
            with self.assertRaises(ValueError):
                after.offer(fresh, submitted=4)
        next_row = paper("c", 0, 1, 0)
        self.assertEqual(after.offer((next_row,), submitted=4).training, (a, next_row))

    def test_frozen_series(self):
        start = Series(freeze_keep=True)
        for j in range(3):
            tick = 4*j
            pending = start.offer((paper(str(tick), 1, 0, -1),), submitted=tick)
            start = pending.resolve((paper(str(tick+1), 1, 0, -1),),
                                    opened=tick+1, closed=tick+2, before=tick+3)
            self.assertEqual(start.supervisor.active.keep, REFERENCE.keep)
            self.assertEqual(len(start.training), j+1)

    def test_unsupported_parent(self):
        for rule in (dict(entry="d", keep=1), dict(entry=0, keep="d")):
            with self.assertRaises(ValueError):
                propose(Supervisor(lang.Rule(rule)), (paper("a", 1, 1, 1),), submitted=0)
