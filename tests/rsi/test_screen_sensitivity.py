"""Exact hand-computed examples for the post hoc screening analysis."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.evidence_lab import screen_sensitivity as s


class Sensitivity(unittest.TestCase):
    def test_keep_on_tie_and_opposite_direction_costs(self):
        # A singleton gain of 1, -1/2, 0 faces a complement of -1/4, 1/2, 1/4.
        result = s.partition({"test": {"a": 1, "b": -.5, "c": 0}}, 1)
        self.assertEqual((result["subsets"], result["remainder"]), (3, 2))
        r = result["per_proposal"]["test"]
        self.assertEqual(r["counts"], dict(same=0, opposite=2, both_tie=0, subset_tie=1, remainder_tie=0))
        self.assertAlmostEqual(r["regret"], 1/3)
        self.assertAlmostEqual(r["opposite_cost"], .25)
        self.assertAlmostEqual(r["half_tie_regret"], 7/24)
        self.assertAlmostEqual(r["opposite"], 2/3)
        self.assertAlmostEqual(r["tie"], 1/3)

    def test_complement_reverses_role_of_ties_and_changes_cost(self):
        r = s.partition({"test": {"a": 1, "b": -.5, "c": 0}}, 2)["per_proposal"]["test"]
        self.assertEqual(r["counts"]["remainder_tie"], 1)
        self.assertEqual(r["counts"]["subset_tie"], 0)
        self.assertEqual(r["regret"], .5)
        self.assertEqual(r["opposite_cost"], r["regret"])

    def test_same_partition_is_applied_to_every_proposal(self):
        # Two identical proposals always reverse together, even with different key orders.
        data = {"first": {"a": 1, "b": -.5, "c": 0}, "second": {"c": 0, "b": -.5, "a": 1}}
        r = s.partition(data, 1)
        self.assertEqual(r["joint_opposite_counts"], [1, 0, 2])
        self.assertAlmostEqual(r["average"]["regret"], 1/3)
        self.assertEqual(r, s.partition(dict(reversed(list(data.items()))), 1))

    def test_positive_negative_and_tied_means(self):
        r = s.partition({"pos": dict(a=.1, b=.2), "neg": dict(a=-.1, b=-.2),
                         "zero": dict(a=1e-14, b=-1e-14)}, 1)
        self.assertEqual(r["per_proposal"]["zero"]["counts"]["both_tie"], 2)
        self.assertEqual(r["joint_opposite_counts"], [2, 0, 0, 0])
        self.assertAlmostEqual(r["average"]["same"], 2/3)
        self.assertEqual(r["average"]["regret"], 0)

    def test_invalid_family_allocations_and_gains(self):
        for vectors, k in (({}, 1), ({"one": {"a": 0, "b": 0}}, 0), ({"one": {"a": 0}}, 1),
                           ({"one": {"a": 0, "b": 0}, "two": {"a": 0, "c": 0}}, 1),
                           ({"one": {"a": 1.1, "b": 0}}, 1)):
            with self.assertRaises(ValueError):
                s.partition(vectors, k)

    def test_missing_seal_prevents_replay(self):
        with TemporaryDirectory() as tmp, patch.object(s, "BASE", Path(tmp)), \
                patch.object(s.diagnostic, "replay") as replay:
            with self.assertRaisesRegex(ValueError, "Missing lock"):
                s.validate()
            replay.assert_not_called()
