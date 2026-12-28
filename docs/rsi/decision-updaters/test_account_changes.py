"""Hand-computed action changes on synthetic paired journal panels."""

import unittest

from account_changes import shifts
from panels import PARENTS


ACTIONS = ("keep", "install", "restore")


def panels():
    # The third coordinate is (before - after) in eighths. Every route
    # occurs, with opposite effects on two restore-to-keep transitions.
    moves = [(0, 0, 0), (0, 1, 2), (0, 2, -1), (1, 0, 1), (1, 1, 0), (1, 2, 0),
             (2, 0, -2), (2, 1, 3), (2, 2, 0), (0, 1, -1), (1, 1, 0), (2, 0, 2)]
    before, after = [], []
    for j in range(2):
        left, right = [], []
        for endpoint in range(2):
            for start in range(2):
                for i, parent in enumerate(PARENTS):
                    key = (endpoint, start, parent)
                    a, b, delta = moves[6 * j + 3 * start + i] if endpoint == 0 else (0, 2, -1)
                    left.append((*key, ACTIONS[a], 0.5, 0, 0, 0, 0))
                    right.append((*key, ACTIONS[b], 0.5 - delta / 8, 1, 1, 1, 1))
        before.append(left)
        after.append(right)
    return before, after


class ActionChangesTest(unittest.TestCase):
    def test_all_routes_share_global_denominator(self):
        before, after = panels()
        out = shifts(before, after, 0)
        self.assertEqual([out[k] for k in ("pairs", "changed", "better", "worse", "tied_changes")],
                         [12, 8, 4, 3, 1])
        self.assertAlmostEqual(out["gain"], 5000 / 12)
        counts = {"keep_keep": (1, 0), "keep_install": (2, 1), "keep_restore": (1, -1),
                  "install_keep": (1, 1), "install_install": (2, 0), "install_restore": (1, 0),
                  "restore_keep": (2, 0), "restore_install": (1, 3), "restore_restore": (1, 0)}
        self.assertEqual(set(out["routes"]), set(counts))
        for name, (n, eighths) in counts.items():
            actual, contribution = out["routes"][name]
            self.assertEqual(actual, n)
            self.assertAlmostEqual(contribution, eighths * 1250 / 12)
        self.assertAlmostEqual(sum(v[1] for v in out["routes"].values()), out["gain"])

    def test_other_endpoint_and_empty_routes(self):
        before, after = panels()
        out = shifts(before, after, 1)
        self.assertEqual([out[k] for k in ("pairs", "changed", "better", "worse", "tied_changes")],
                         [12, 12, 0, 12, 0])
        self.assertEqual(out["gain"], -1250)
        self.assertEqual(out["routes"], {a + "_" + b: [12, -1250] if (a, b) == ("keep", "restore")
                                         else [0, 0] for a in ACTIONS for b in ACTIONS})
        reverse = shifts(after, before, 1)
        self.assertEqual(reverse["routes"]["restore_keep"], [12, 1250])
        self.assertEqual(reverse["better"], 12)

    def test_identical_actions(self):
        before, _ = panels()
        out = shifts(before[:1], before[:1], 0)
        self.assertEqual(out["pairs"], 6)
        for key in ("gain", "changed", "better", "worse", "tied_changes"):
            self.assertEqual(out[key], 0)

    def test_misaligned_or_inconsistent_pair(self):
        for index, value in ((0, 1), (1, 1), (2, PARENTS[1]), (3, "unknown"), (4, 0.25)):
            before, after = panels()
            # First row is a keep-keep pair. Its loss must not change.
            row = list(after[0][0])
            row[index] = value
            after[0][0] = tuple(row)
            with self.subTest(index=index), self.assertRaises(ValueError):
                shifts(before, after, 0)

    def test_unequal_journals_or_rows(self):
        before, after = panels()
        for left, right in ((before[:-1], after), (before, after[:-1])):
            with self.assertRaises(ValueError):
                shifts(left, right, 0)
        after[1].pop(3)
        with self.assertRaises(ValueError):
            shifts(before, after, 0)


if __name__ == "__main__":
    unittest.main()
