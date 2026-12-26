"""Tests for the post hoc audit. All examples are synthetic."""
from fractions import Fraction
from itertools import permutations, product
import unittest

from scripts.evidence_lab import audit_decision_baselines as ab


def opportunity(name, gain, action, gate=1, audit=1):
    return dict(slot=name, decision=action, task=name[0], feedback_gain=gain, gate_gain=gate, audit_gain=audit)


def two_articles(first, second):
    return {"a": ("J1", Fraction(first, 100)), "b": ("J2", Fraction(second, 100))}


class FixedComparisons(unittest.TestCase):
    def test_direction_and_denominators(self):
        rows = [opportunity("A1", .02, "accept"), opportunity("A2", -.02, "rollback", gate=-1),
                opportunity("B1", 0, "reject", audit=0), opportunity("B2", 0, "failed")]
        vec = {"A1": two_articles(1, 3), "A2": two_articles(-1, -3), "B1": two_articles(0, 0)}
        summary = ab.subsets(rows, vec)
        same = summary["all"]
        self.assertEqual((same["opportunities"], same["valid"], same["non_ties"]), (4, 3, 2))
        self.assertEqual(same["observed"]["correct"], 2)
        self.assertEqual(same["both_positive"]["accept"], 1)
        self.assertEqual(same["both_positive"]["observed_advantage"], 0)
        self.assertEqual(same["keep"]["regret"], same["replace"]["regret"])
        self.assertAlmostEqual(same["replace"]["observed_advantage"], 20_000 / 3, places=5)
        self.assertEqual(summary["omit_A"]["valid"], 1)
        self.assertEqual(summary["omit_B"]["keep"]["regret"], 10_000)

    def test_repeat_learners_does_not_increase_precision(self):
        rows = [opportunity("A1", .02, "accept")]
        vec = {"A1": two_articles(1, 3)}
        repeated = ab.compare(rows * 3, vec)
        self.assertEqual(repeated["distinct_slots"], 1)
        self.assertEqual(repeated["keep"]["se"], 10_000)
        self.assertEqual(ab.compare(rows, vec)["keep"], repeated["keep"])
        self.assertEqual(repeated["articles"], 2)
        with self.assertRaisesRegex(ValueError, "disagree"):
            ab.compare(rows, {"A1": two_articles(-1, -3)})

    def test_threshold_and_history_are_unused(self):
        for g, a in ((ab.d.TOL, 1), (1, 0), (-.1, -.1)):
            self.assertFalse(ab.choose("both_positive", dict(gate_gain=g, audit_gain=a)))
        self.assertTrue(ab.choose("both_positive", dict(gate_gain=.001, audit_gain=.002)))
        with self.assertRaises(ValueError):
            ab.choose("other", {})

    def test_journal_match_is_exact_and_year_specific(self):
        a = {"A": [dict(year=2025, journal="X"), dict(year=2021, journal="Y")]}
        b = {"B": [dict(year=2025, journal=x) for x in "XXYy"] + [dict(year=2020, journal="X")]}
        result = ab.overlap(a, b)
        self.assertEqual(result["all"], dict(journals=2, articles=3))
        self.assertEqual(result["through_2024"]["articles"], 1)
        self.assertEqual(result["only_2025"]["articles"], 2)

    def test_article_level_cancellation_cannot_be_inferred_from_means(self):
        rows, vec = [], {}
        for p, e, (i, j) in product("EF", ("pdf", "cited"), permutations(range(4), 2)):
            key = p, e, i, j
            delta = [10, 7, 6, 7][i] - [10, 7, 6, 7][j]
            vec[key] = two_articles(delta, delta)
            for learner, g in product((1, 2, 3), (2, 3)):
                change = p == "F" and e == "cited" and (i, j, learner) in {(1, 0, 1), (2, 0, 3), (3, 2, 1)}
                action = "accept" if change and g == 3 else "reject"
                rows.append(dict(slot=key, learner=learner, task=f"{p}-{e}", generation=g, decision=action))
        report = ab.transition(rows, vec)
        self.assertEqual(report["comparisons"]["omit_F-cited"]["reduction"], 0)
        self.assertAlmostEqual(report["comparisons"]["all"]["reduction"], -60_000/144, places=5)
        vec["F", "cited", 3, 1] = two_articles(-1, 1)
        with self.assertRaisesRegex(ValueError, "identical"):
            ab.transition(rows, vec)
