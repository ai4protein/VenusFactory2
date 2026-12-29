"""Hand-built traces. No stored panels, model calls or trajectory runner."""
from dataclasses import replace
import unittest

from check_path import verify
from pathways import Move, Panel, Selector, Version


def gate(i, r):
    return Selector({"install": i, "restore": r})


RAW = gate("a", "r")
START = Version(RAW, RAW)
A = Version(gate(1, 0), gate(1, 0))
B = Version(gate(0, 1), gate(1, 1))
C = Version(gate(0, 0), gate(0, 1))
FIRST = Move("install", (0, 1, None), 1)
SECOND = Move("install", (1, 2, 0), 1)
FAILED = Move("failed", (2, None, None), 0)


class Synthetic(Panel):
    def __init__(self):
        self.seen = []

    def inputs(self, current, proposed, previous):
        self.seen.append((current, proposed, previous))
        # At depth > 0 raw picks restore, subtracting SEM picks install.
        return (3, 4, 0, 2, 0, 0, 0, 0, 0, 0) if previous else (3,) + (0,)*9


class PathTests(unittest.TestCase):
    def test_four_rules_and_previous_duplicate(self):
        offers = [A, B, A, None]
        later = Move("restore", (2, None, 1), 2)
        final = Move("failed", (1, None, None), 0)
        cases = {
            "native": [FIRST, SECOND, later, final],
            "install": [FIRST, SECOND, Move("keep", (2, None, 1), 0), FAILED],
            "shrunk": [FIRST, SECOND, later, final],
            "audit": [FIRST, Move("restore", (1, 2, 0), 2),
                      Move("install", (0, 3, None), 1), Move("failed", (3, None, None), 0)],
        }
        for mode, moves in cases.items():
            with self.subTest(mode=mode):
                self.assertTrue(verify(Synthetic(), offers, mode, moves))
        with self.assertRaises(ValueError):
            verify(Synthetic(), offers, "audit", cases["native"])

    def test_gate_only_edit_and_reinstallation(self):
        # A gate that always votes restore cannot select itself at G1.
        v = Version(RAW, gate(0, 1))
        moves = [FIRST, Move("restore", (1, 2, 0), 2),
                 Move("install", (0, 3, None), 1), Move("repeat", (3, None, None), 0)]
        self.assertTrue(verify(Synthetic(), (v, A, v, v), "native", moves))

    def test_84_isolated_probes(self):
        panel = Synthetic()
        offers = (A, B, B, None)
        moves = [FIRST, SECOND, Move("repeat", (2, None, None), 0), FAILED]
        # START is a deeper ancestor. Restoration pops one level, never two.
        probes = [START, A, C, B, C, None]*14
        back = Move("restore", (2, None, 1), 2)
        new = Move("install", (2, 5, 1), 1)
        follow = [back, back, new, moves[2], new, FAILED]*14
        self.assertTrue(verify(panel, offers, "native", moves, follow, probes))
        self.assertEqual(panel.seen[2], (B.review, START.review, A.review))
        self.assertEqual(panel.seen[-1], (B.review, C.review, A.review))
        for i, wrong in [(0, (2, None, 0)), (4, (2, 9, 1)), (82, (5, 5, 2))]:
            broken = follow.copy()
            broken[i] = replace(follow[i], alternatives=wrong)
            with self.assertRaises(ValueError):
                verify(panel, offers, "native", moves, broken, probes)
        for fs, ps, mode in ((follow, probes, "audit"), (follow, probes[:-1], "native"),
                             (follow[:-1], probes[:-1], "native")):
            with self.assertRaises(ValueError):
                verify(panel, offers, mode, moves, fs, ps)

    def test_ties_and_tampering(self):
        zeros = Version(gate(0, 1), gate(0, 0))
        offers = [zeros, C, None, zeros]
        kept = Move("keep", (1, 2, 0), 0)
        moves = [FIRST, kept, Move("failed", (1, None, None), 0),
                 Move("repeat", (1, None, None), 0)]
        self.assertTrue(verify(Synthetic(), offers, "native", moves))
        for i, bad in [(0, replace(FIRST, chosen=True)), (1, replace(kept, chosen=2)),
                       (1, replace(kept, alternatives=(1, 2, None))),
                       (2, moves[3]), (3, moves[2]), (3, None)]:
            broken = moves.copy()
            broken[i] = bad
            with self.assertRaises(ValueError):
                verify(Synthetic(), offers, "native", broken)
        for mode, seq, trace in (("other", offers, moves), ("native", offers[:-1], moves),
                                 ("audit", offers, []), ("native", [3]*4, moves)):
            with self.assertRaises(ValueError):
                verify(Synthetic(), seq, mode, trace)


if __name__ == "__main__":
    unittest.main()
