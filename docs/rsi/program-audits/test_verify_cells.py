"""Hand-calculated fictional menus. No study code or data are needed."""

import unittest

from verify_cells import verify


MOVES = [0, 1, 2] * 9
SAME = ((0, 1), (1, 0), (0, 1))
APART = ((0, 1), (2, 3), (4, 5))
TRIANGLE = ((0, 1), (1, 2), (2, 0))
STAR = ((0, 1), (0, 2), (0, 3))


def block(v=(0, 0, 0), pairs=SAME):
    return [dict(m=m, a=a, pairs=pairs, v=v) for m, a in enumerate(MOVES)]


def forced(v, pairs=APART):
    rows = block()
    rows[0].update(v=v, pairs=pairs)
    return rows


class VerifyCellsTest(unittest.TestCase):
    def test_weighting_and_exercised_harm_not_regret(self):
        panel = [[block((0, 1, 2), APART), block((2, 1, 1), APART)],
                 [block((1, 1, 0), APART)]]
        answer = verify(panel, MOVES)
        self.assertEqual(answer["full"], dict(rows=81, wins=[27, 0, 27],
                         harms=[27, 27, 54], mistakes=[9, 9, 18], oracle=1.5,
                         same_optimal_changes=None, same_changed_journals=None))
        # First three selected indices 16, 9, 8 have moves 1, 0, 2.
        self.assertEqual(answer["ordinary"], dict(rows=3, wins=[1, 0, 1],
                         harms=[1, 1, 2], mistakes=[0, 0, 1], oracle=1.5,
                         same_optimal_changes=0, same_changed_journals=0))
        self.assertEqual(answer["ordinary"], answer["diverse"])

    def test_diversity_precedes_distance_then_hash(self):
        rows = block()
        rows[16].update(pairs=((0, 1), (1, 0), (2, 3)), v=(0, 0, 1))
        rows[6].update(pairs=TRIANGLE, v=(2, 1, 1))
        result = verify([[rows]], MOVES)
        self.assertEqual(result["ordinary"]["wins"], [0, 0, 1])
        self.assertEqual(result["diverse"]["wins"], [1, 0, 0])
        rows[14].update(pairs=APART, v=(1, 2, 1))
        self.assertEqual(verify([[rows]], MOVES)["diverse"]["wins"], [0, 1, 0])

    def test_forward_shift_and_tied_optima(self):
        # Recipient journal sequence 0,0,1,2,3 and shift +2 changes the
        # first four rows. The reverse rotation would touch four journals.
        a, b = forced((2, 0, 0)), forced((0, 1, 1))
        out = verify([[a, a], [b], [b], [a]], MOVES)["diverse"]
        self.assertEqual((out["same_optimal_changes"], out["same_changed_journals"]), (4, 3))
        self.assertEqual(out["wins"], [3, 0, 0])

    def test_same_menu_requires_full_membership_pattern(self):
        a = forced((2, 1, 1), TRIANGLE)
        b = forced((0, 1, 1), STAR)
        self.assertEqual(verify([[a], [b]], MOVES)["diverse"]["same_optimal_changes"], 0)
        # Ordinary selects 16,9,26 for journal zero and 3,24,26 for journal
        # three. Menu 26 has matching geometry in those two blocks only.
        panel = [[block(), block(), a], [block()], [block()], [block(), block(), b]]
        panel[0][2][26].update(pairs=APART, v=(1, 1, 0))
        panel[3][2][26].update(pairs=APART, v=(1, 0, 0))
        out = verify(panel, MOVES)["ordinary"]
        self.assertEqual((out["same_optimal_changes"], out["same_changed_journals"]), (2, 2))

    def test_wrong_move_or_menu_order(self):
        rows = block()
        for bad in (rows[:-1], rows[::-1], [rows[0] | {"a": 1}] + rows[1:]):
            with self.assertRaises(ValueError):
                verify([[bad]], MOVES)


if __name__ == "__main__":
    unittest.main()
