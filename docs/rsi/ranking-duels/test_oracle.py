"""Synthetic rank-only examples with hand-computed decisions."""

from fractions import Fraction as F
import unittest

from oracle import step


ZERO = (0,) * 6
JOINT = (0, 0, 0, 0, 0, 120)
FIRST = (120, 0, 0, 0, 0, 0)
BASE = (12, 36, 12, 18, 6, 36)

# Base utilities 127, 69, 81, 50, 77, 66, 48, 42. Row zero is pinned.
EDGE = (
    (7, 7, 1, 7, 6, 7), (5, 0, 3, 5, 2, 6),
    (3, 5, 4, 0, 7, 5), (6, 1, 2, 1, 1, 4),
    (0, 6, 6, 2, 5, 3), (4, 4, 0, 6, 4, 2),
    (2, 2, 7, 4, 0, 1), (1, 3, 5, 3, 3, 0),
)
# The held runner scores 79. Rows 2 and 4 both score 91, with 2 and 3
# improving coordinates, respectively, when compared with row 1.
TIED = (
    (2, 0, 3, 7, 2, 7), (6, 1, 0, 6, 7, 6),
    (1, 6, 2, 5, 4, 5), (4, 4, 1, 0, 1, 4),
    (7, 7, 7, 1, 0, 3), (3, 3, 5, 3, 3, 2),
    (0, 5, 6, 2, 6, 1), (5, 2, 4, 4, 5, 0),
)
CUE = (1, -1, 2, -2, 3, -3)
DELTA = (1, -1, 1, -1, 1, -1)


class OracleTest(unittest.TestCase):
    def test_positive_edge_and_anchor_exclusion(self):
        stack = (FIRST, JOINT)
        result = step(EDGE, stack, ZERO, (), "full", True)
        self.assertEqual(result, dict(
            draft=BASE, choice="A", compare="A", probe=True, read=(2, 1),
            runners={"H": 1, "A": 2, "R": 3},
            vote={"H": F(), "A": F(12), "R": F(-19)}, after=stack + (BASE,),
        ))
        self.assertTrue(all(type(v) is F for v in result["vote"].values()))
        rotated = EDGE[1:] + EDGE[:1]
        shifted = step(rotated, stack, ZERO, (), "full", False)
        self.assertEqual(shifted["read"], (7, 1))
        self.assertFalse(shifted["probe"])
        self.assertEqual(shifted["after"], result["after"])

    def test_refusal_probe_and_large_negative_vote(self):
        at_edge = step(EDGE, (JOINT, BASE), ZERO, (), "full", True)
        self.assertEqual(at_edge["vote"], {"H": F(), "R": F(-12)})
        self.assertEqual((at_edge["choice"], at_edge["compare"], at_edge["read"]),
                         ("H", "R", (2, 1)))
        for arm, allow, paid in (("full", True, (0, 2)), ("always", True, (2, 3)),
                                 ("always", False, (0, 2))):
            r = step(EDGE, (FIRST, BASE), ZERO, (), arm, allow)
            self.assertEqual(r["vote"]["R"], -31)
            self.assertEqual(r["read"], paid)
            self.assertEqual(r["probe"], paid == (2, 3))

    def test_force_probe_still_requires_distinct_runners(self):
        aligned = tuple((i,) * 6 for i in range(8))
        r = step(aligned, (FIRST, JOINT), ZERO, (), "always", True)
        self.assertEqual(r["runners"], {"H": 6})
        self.assertIsNone(r["compare"])
        self.assertEqual(r["read"], (7, 6))
        self.assertFalse(r["probe"])
        self.assertEqual(r["after"], (FIRST, JOINT))

    def test_remove_return_before_collapsing_identical_offers(self):
        stack = (BASE, JOINT)
        for arm in ("full", "never", "always"):
            r = step(EDGE, stack, ZERO, (), arm, True)
            self.assertEqual(r["runners"], {"H": 1, "R": 2})
            self.assertEqual(r["choice"], "R")
            self.assertEqual(r["after"], (BASE,))
            self.assertEqual(r["read"], (0, 2) if arm == "never" else (2, 1))
        r = step(EDGE, stack, ZERO, (), "no_return", True)
        self.assertEqual(r["runners"], {"H": 1, "A": 2})
        self.assertEqual(r["after"], stack + (BASE,))

    def test_distinct_weight_and_vote_ties(self):
        r = step(TIED, (FIRST, JOINT), ZERO, (), "full", True)
        self.assertEqual(r["runners"], {"H": 1, "A": 2, "R": 4})
        self.assertEqual(r["vote"], {"H": F(), "A": F(12), "R": F(12)})
        self.assertEqual((r["choice"], r["compare"], r["read"]), ("R", "R", (4, 1)))
        tie = step(TIED, (FIRST,), ZERO, (), "cold", True)
        self.assertEqual(tie["vote"], {"H": F(), "A": F()})
        self.assertEqual((tie["choice"], tie["compare"], tie["read"]), ("H", "A", (4, 2)))

    def test_context_and_outcome_orientation(self):
        history = (
            ("A", 1, 2, ZERO, (-5, 5, 2, -1, -3, -1), -1, True),
            ("R", 1, 3, ZERO, (1, 6, 7, -5, -7, -3), -1, True),
        )
        r = step(TIED, (FIRST, JOINT), ZERO, history, "approve", True)
        self.assertEqual(r["draft"], BASE)
        self.assertEqual(r["vote"], {"H": F(), "A": F(-8), "R": F(-8)})
        self.assertEqual((r["choice"], r["compare"], r["read"]), ("H", "R", (1, 4)))
        # A matching sign alone and a matching count alone each weigh 2.
        # A result of zero contributes its weight only to the denominator.
        extra = (
            ("A", 1, 3, CUE, (1, 6, 7, -5, -7, -3), 1, True),
            ("A", -1, 2, CUE, (1, -1, 1, -1, -1, -1), 0, False),
        )
        r = step(TIED, (FIRST, JOINT), ZERO, history + extra, "approve", True)
        self.assertEqual(r["vote"]["A"], F(12) - F(40, 10))
        self.assertEqual(r["vote"]["R"], F(-8))
        self.assertEqual(r["choice"], "A")

    def test_conditioned_mass_and_ablation_modes(self):
        history = (("A", -1, 3, CUE, DELTA, 1, True),)
        # The conditioned and unconditioned positive masses before rounding
        # are (18,14,22,1,22,6) and (12,12,15,1,15,6), respectively.
        weighted = (26, 20, 32, 1, 32, 9)
        single = (24, 24, 29, 2, 29, 12)
        current = (18, 30, 24, 6, 24, 18)
        for arm, expected in (
            ("full", weighted), ("generate", weighted), ("no_return", weighted),
            ("always", weighted), ("never", weighted), ("cold", current),
            ("approve", current), ("unconditional", single), ("constant", BASE),
        ):
            with self.subTest(arm=arm):
                r = step(EDGE, (JOINT,), CUE, history, arm, True)
                self.assertEqual(r["draft"], expected)
                self.assertEqual(sum(r["draft"]), 120)
        for prior in (ZERO, tuple(-i for i in CUE)):
            shifted = (("A", -1, 3, prior, DELTA, 1, True),)
            r = step(EDGE, (JOINT,), CUE, shifted, "full", True)
            self.assertEqual(r["draft"], single)
        # Reassigning the sign must reconstruct y, even if mistake is unchanged.
        rotated = (("A", -1, 3, CUE, DELTA, -1, True),)
        self.assertEqual(step(EDGE, (JOINT,), CUE, rotated, "full", True)["draft"],
                         (9, 39, 15, 15, 15, 27))
        # Reversing both the rank contrast and the outcome restores y.
        flipped = (("A", 1, 3, CUE, tuple(-i for i in DELTA), -1, True),)
        self.assertEqual(step(EDGE, (JOINT,), CUE, flipped, "full", True)["draft"],
                         weighted)

    def test_fractional_vote_and_generators_without_learned_approval(self):
        # A zero result adds weight to n. Opposite rank contrasts cancel in
        # generation, leaving the same candidate as at the empty history.
        history = (
            ("A", -1, 3, ZERO, DELTA, 1, False),
            ("R", -1, 3, ZERO, DELTA, -1, True),
            ("A", -1, 3, ZERO, DELTA, 0, False),
        )
        for arm in ("full", "approve", "always", "never", "unconditional", "no_return",
                    "cold", "constant", "generate"):
            r = step(TIED, (JOINT,), ZERO, history, arm, True)
            self.assertEqual(r["draft"], BASE)
            learned = arm not in ("cold", "constant", "generate")
            self.assertEqual(r["vote"]["A"], F(20 if learned else 12))
            self.assertEqual(r["probe"], not learned or arm == "always")
        r = step(TIED, (JOINT,), ZERO, history[:1] + history[2:] * 3, "approve", True)
        self.assertEqual(r["vote"]["A"], F(12) + F(40, 7))

    def test_remainder_tie_prefers_low_index(self):
        # Proportions 1,1,1,1,4,1 leave six identical remainders and two seats.
        r = step(EDGE, (JOINT,), (-1, -5, -1, -2, 3, -5), (), "cold", False)
        self.assertEqual(r["draft"], (14, 14, 13, 13, 53, 13))

    def test_rejects_labels_and_invalid_inputs(self):
        args = (EDGE, (JOINT,), ZERO, (), "full", True)
        for index, bad in (
            (0, tuple(row + (0,) for row in EDGE)), (0, (EDGE[0],) * 8),
            (1, ()), (1, (ZERO,)), (2, (True,) * 6),
            (3, (("H", -1, 3, ZERO, DELTA, 1, True),)),
            (3, (("A", -1, 3, ZERO, DELTA, 2, True),)),
            (4, "unknown"), (5, 1),
        ):
            with self.assertRaises(ValueError):
                step(*args[:index], bad, *args[index + 1:])


if __name__ == "__main__":
    unittest.main()
