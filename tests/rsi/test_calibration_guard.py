"""Synthetic checks of separate, immutable entry and retention decisions."""
from dataclasses import FrozenInstanceError, replace
from fractions import Fraction as Q
from itertools import product
from unittest import TestCase
from unittest.mock import patch

from agent.scientist.evidence_lab import calibration_guard as guard
from agent.scientist.evidence_lab.calibrated_review import Panel, calibrate, votes
from agent.scientist.evidence_lab.calibration_guard import Admission, Prepared, Vote, freeze
from agent.scientist.evidence_lab.offline_replay import Rule, State
from agent.scientist.evidence_lab.paired_review import Observation


def rule(entry, keep):
    return Rule({"entry": entry, "keep": keep})


def example(key, trial=1, audit=1, first=1):
    return Observation(key, (Q(first, 2), Q()), Q(trial), Q(audit))


SUPPORT = tuple(example(str(i)) for i in range(4))
SIGNALS = (Q(1, 2), Q())


class VoteTests(TestCase):
    def test_all_binary_combinations(self):
        for values in product((False, True), repeat=6):
            cold, warm, *reduced = values
            v = Vote(cold, warm, tuple(reduced))
            disagreements = sum(x != warm for x in reduced)
            self.assertIs(v.stable, cold if disagreements else warm)
            self.assertIs(v.majority, cold if disagreements > 1 else warm)

    def test_binary_votes_only(self):
        for cold, warm, rest in ((1, True, (True,)*4), (True, 0, (True,)*4),
                                 (True, True, [True]*4), (True, True, (False,)*3),
                                 (True, True, (True, True, False, 1))):
            with self.assertRaises(ValueError):
                Vote(cold, warm, rest)


class GuardTests(TestCase):
    def test_drop_replays_later_actions_for_both_decisions(self):
        # Only the first support example is declined. Dropping it must create
        # a new first refusal. Slicing the full history would erase all credit.
        prepared = freeze(rule("under", "under"), SUPPORT)
        admission = prepared.observe(SIGNALS)
        expected = Vote(False, True, (True,)*4)
        self.assertEqual(admission.entry, expected)
        self.assertEqual(admission.trial(Q(1)), expected)
        self.assertTrue(admission.entry.stable)

    def test_reduced_votes_follow_original_support_order(self):
        support = tuple(example(str(i), t) for i, t in enumerate((-1, 1, -1, 1)))
        entry = freeze(rule("last", 0), support).observe(SIGNALS).entry
        self.assertEqual(entry, Vote(False, True, (True, True, True, False)))
        self.assertFalse(entry.stable)
        self.assertTrue(entry.majority)
        reverse = freeze(rule("last", 0), support[::-1]).observe(SIGNALS).entry
        self.assertEqual(reverse, Vote(False, False, (False, False, False, True)))

    def test_forced_retention_after_decline_and_no_future_inputs(self):
        prepared = freeze(rule(["sub", "n", 3], "trial_delta"), SUPPORT)
        admission = prepared.observe(SIGNALS)
        self.assertIsInstance(prepared, Prepared)
        self.assertIsInstance(admission, Admission)
        self.assertEqual(admission.entry, Vote(False, True, (False,)*4))
        self.assertFalse(admission.entry.majority)
        self.assertTrue(admission.trial(Q(1)).stable)
        self.assertFalse(admission.trial(Q(-1)).stable)
        self.assertFalse(admission.trial(Q()).majority)
        self.assertEqual(prepared.observe(SIGNALS).entry, admission.entry)
        with self.assertRaises(TypeError):
            prepared.observe(SIGNALS, Q(1))
        with self.assertRaises(TypeError):
            admission.trial(Q(), audit=Q(1))
        with self.assertRaises(TypeError):
            Admission(prepared, SIGNALS, admission.entry)

    def test_precompute_once_and_freeze(self):
        program = rule("avg", "over")
        with patch.object(guard, "calibrate", wraps=calibrate) as replay:
            prepared = freeze(program, SUPPORT)
            self.assertEqual(replay.call_count, 6)
            for target in (SIGNALS, (Q(-1), Q()), SIGNALS):
                admission = prepared.observe(target)
                admission.trial(Q(1, 2))
            self.assertEqual(replay.call_count, 6)
        with self.assertRaises(FrozenInstanceError):
            prepared._states = ()
        with self.assertRaises(FrozenInstanceError):
            admission.entry = None
        with self.assertRaises(FrozenInstanceError):
            admission.entry.warm = False

    def test_invalid_inputs(self):
        program = rule(0, 1)
        repeat = SUPPORT[:3] + (replace(SUPPORT[0], trial=Q()),)
        for support in (None, list(SUPPORT), SUPPORT[:-1], SUPPORT + SUPPORT[:1],
                        repeat, SUPPORT[:3] + (object(),)):
            with self.assertRaises(ValueError):
                freeze(program, support)
        with self.assertRaises(ValueError):
            freeze(program.to_data(), SUPPORT)
        prepared = freeze(program, SUPPORT)
        for signals in (None, list(SIGNALS), SIGNALS[:1], SIGNALS + (Q(),), SUPPORT[0]):
            with self.assertRaises(ValueError):
                prepared.observe(signals)
        for value in (None, 0, True, 0.5, Q(-11, 10), Q(11, 10), Q(1, 2**32)):
            with self.assertRaises(ValueError):
                prepared.observe((value, Q()))
            with self.assertRaises(ValueError):
                prepared.observe((Q(), value))
            with self.assertRaises(ValueError):
                prepared.observe(SIGNALS).trial(value)


class IntegrationTests(TestCase):
    def test_six_votes_against_native_replay(self):
        support = (example("a", 1, -1), example("b", -1, 1, -1),
                   example("c", 0, 1), example("d", 1, 0))
        targets = tuple(example(f"t{i}", t, 0, x)
                        for i, (x, t) in enumerate(product((-1, 0, 1), repeat=2)))
        panel = Panel(1, (support,), targets)
        subsets = [(), support] + [tuple(x for k, x in enumerate(support) if k != i)
                                   for i in range(4)]
        for program in (rule("under", "rate"), rule("last", "under"),
                        rule(["sub", "avg", "d"], ["add", "prefix_delta", "trial_delta"]),
                        rule(["sub", "n", 1], ["sub", "u", "over"])):
            prepared = freeze(program, support)
            cold, = votes(program, panel, cold=True)
            warm, = votes(program, panel)
            for item, a, b in zip(targets, cold, warm, strict=True):
                admission = prepared.observe(item.signals)
                entry, keep = admission.entry, admission.trial(item.trial)
                self.assertEqual((entry.cold, keep.cold), (a.entry, a.keep))
                self.assertEqual((entry.warm, keep.warm), (b.entry, b.keep))
                expected = []
                for subset in subsets:
                    state = State(program)
                    for x in subset:
                        step = state.begin((x.signals,))
                        state = step.trial((x.trial,)).finish((x.audit,))
                    step = state.begin((item.signals,))
                    expected.append((step.admit[0], step.trial((item.trial,)).forced[0]))
                self.assertEqual(list(zip((entry.cold, entry.warm, *entry.reduced),
                                          (keep.cold, keep.warm, *keep.reduced), strict=True)),
                                 expected)
