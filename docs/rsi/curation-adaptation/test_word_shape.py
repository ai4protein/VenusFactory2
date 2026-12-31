"""Synthetic word forms and article assignments, without labels."""
import unittest

import pairing as p
import word_shape as s


def episode(n, name):
    return dict(role=name, venue=n + 500, support=2 * n, target=2 * n + 1)


class Rounding(unittest.TestCase):
    def test_ties_up(self):
        self.assertEqual([s.scale(a, 16) for a in range(4)], [0, 63, 125, 188])
        self.assertEqual(s.scale(0, 1), 0)
        self.assertEqual(s.scale(1, 1), 1000)
        self.assertEqual(s.scale(2, 3), 667)

    def test_invalid(self):
        for a, b in [(1, 0), (0, 0), (4, 3), (False, 8), (-1, 1), (1.0, 2)]:
            with self.assertRaises(ValueError):
                s.scale(a, b)
        with self.assertRaises(ValueError):
            s.flag(1)


class Projection(unittest.TestCase):
    def test_original_case_and_full_context(self):
        words = p.occurrences(["Aa, A22a ...", "aA Δδ x"])
        self.assertEqual(s.project(words, [1, 0, 4, 3]), [
            [250, 250, 0, 1000, 500, 1000, 0, 500, 0, 0, 1000, 250],
            [125, 500, 1000, 0, 0, 1000, 0, 500, 250, 0, 1000, 0],
            [63, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1000],
            [125, 500, 1000, 0, 0, 1000, 0, 500, 0, 1000, 1000, 750],
        ])

    def test_nfkc_and_expansion(self):
        words = p.occurrences(["Ａ A a a a a ß"])
        r, t = s.project(words, [0, 6])
        self.assertEqual(r, [63, 1000, 0, 0, 0, 0, 0, 0, 1000, 1000, 0, 0])
        self.assertEqual(t, [63, 0, 0, 0, 0, 0, 0, 500, 0, 1000, 0, 1000])

    def test_neighbour_without_recurrence(self):
        words = p.occurrences(["foo 7A bar 8888 baz"])
        rows = s.project(words, [0, 2, 3])
        self.assertEqual([r[10] for r in rows], [1000, 1000, 0])
        self.assertEqual([r[11] for r in rows], [0, 667, 1000])

    def test_length_cap_single(self):
        row, = s.project(p.occurrences(["a" * 25]), [0])
        self.assertEqual(row, [1000, 0, 0, 0, 0, 0, 0, 960, 0, 0, 0, 0])

    def test_no_spelling(self):
        left = s.project(p.occurrences(["XxA10 oo FoO"]), [0, 1, 2])
        right = s.project(p.occurrences(["RrW76 ss YsS"]), [0, 1, 2])
        self.assertEqual(left, right)
        self.assertTrue(all(type(z) is int and 0 <= z <= 1000 for row in left for z in row))

    def test_only_locked_positions(self):
        for bad in ([0, 0], [-1], [1], [False]):
            with self.assertRaises(ValueError):
                s.project(p.occurrences(["aa"]), bad)


class Separation(unittest.TestCase):
    def test_routes(self):
        plan = s.routes([episode(n, k) for n, k in enumerate(p.ROLES)])
        self.assertEqual(set(plan["teaching"]), set(range(10)))
        self.assertEqual(plan["observations"], {10: (5, "support"), 12: (6, "support")})
        self.assertEqual(plan["endpoints"], {11: (5, "target"), 13: (6, "target")})

    def test_conflict(self):
        for second in [dict(episode(1, "other"), target=0), episode(1, "test")]:
            with self.assertRaises(ValueError):
                s.routes([episode(0, "fit"), second])

    def test_anonymous_venue(self):
        episodes = [episode(0, "wave1"), episode(1, "same"), dict(episode(2, "same"), venue=501)]
        authors = {k: dict(people=[k % 5], group="DrugProt") for k in range(6)}
        self.assertEqual(s.reduce_venues(episodes, authors), [
            ["wave1", 0, "DrugProt", False], ["same", 1, "DrugProt", False], ["same", 1, "DrugProt", True]])
        authors[3]["group"] = "ProGene"
        with self.assertRaises(ValueError):
            s.reduce_venues(episodes, authors)
