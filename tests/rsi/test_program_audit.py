"""Counterfactual costs and compatible reassignments of blinded article pairs."""
from itertools import combinations, permutations, product
import unittest

from agent.scientist.evidence_lab.program_audit import (
    errors, features, reassign, rotation, signature, winners,
)


class ProgramAuditTests(unittest.TestCase):
    def test_tie_regret_and_harm(self):
        self.assertEqual(errors([1, 2, 1]), (1, 0, 0))
        self.assertEqual(errors([2, 0, 1]), (0, 2, 1))
        self.assertEqual(winners((2, 0, 2)), (0, 2))
        self.assertEqual(winners((1, 1, 1)), (0, 1, 2))
        for invalid in ([1, True, 0], [3, 0, 0], [-1, 0, 1], [0, 1]):
            with self.assertRaises(ValueError):
                errors(invalid)

    def test_matching_signature_means_jointly_possible_returns(self):
        # Exhaustively compare realizable triples on a five-position subuniverse.
        options = list(combinations(range(5), 2))
        lookup = {}
        for panel in product(options, repeat=3):
            possible = {tuple(y[a] + y[b] for a, b in panel) for y in product(range(2), repeat=5)}
            key = signature(panel)
            self.assertEqual(lookup.setdefault(key, possible), possible)
            self.assertEqual(sum(key), 8)
        # Equal pairwise distances alone miss the triple overlap.
        self.assertNotEqual(signature([(0, 1), (0, 2), (0, 3)]),
                            signature([(0, 1), (0, 2), (1, 2)]))

    def test_maximum_crossing_including_unsorted_dominant_groups(self):
        for group in ([3], [1, 1, 1], [4, 0, 2, 2], [1, 1, 2, 1, 0, 1], [3, 2, 3, 2]):
            donor, best = rotation(group)
            self.assertEqual(sorted(donor), list(range(len(group))))
            self.assertEqual(best, max(sum(a != b for a, b in zip(group, p)) for p in permutations(group)))
            self.assertEqual(sum(group[i] != group[d] for i, d in enumerate(donor)), best)

    def test_pooling_changes_menu_matching_but_not_actions(self):
        pairs = [((0, 1), (0, 2), (1, 2))] * 4
        inputs = ([0, 1, 2, 3], [0, 1, 0, 0], [0, 0, 1, 2], pairs)
        self.assertEqual(reassign(*inputs), ([0, 1, 2, 3], 0))
        self.assertEqual(reassign(*inputs, within_menu=False), ([1, 0, 2, 3], 2))
        with self.assertRaises(ValueError):
            reassign(*inputs[:3], pairs[:-1])

    def test_only_unlabeled_features(self):
        ranks = [list(range(8))] * 4
        self.assertEqual(features([(0, 1), (0, 2), (3, 4)], ranks, [True, False]),
                         (0.5, 1, 1, -0.5, -1, 1, 0))
        for bad in ((1, 1), (2, 8), (True, 2)):
            with self.assertRaises(ValueError):
                signature([bad] * 3)
