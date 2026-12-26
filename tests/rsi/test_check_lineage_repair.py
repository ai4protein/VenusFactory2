"""Synthetic histories for the independent gate repair search."""
from copy import deepcopy
from fractions import Fraction
from random import Random
from unittest import TestCase

from scripts.evidence_lab.check_lineage_repair import propose


def _features(batch):
    mean = Fraction(sum(batch), len(batch))
    spread = sum(abs(x-mean) for x in batch) / len(batch)
    return int(mean*256), int(spread*256)


def _oracle(gate, cases):
    # Scan every integer threshold, without using the implementation's
    # crossing calculation. Deduplicate the resulting binary decisions.
    def votes(values, center):
        representatives = {}
        for cutoff in sorted(range(-100, 101), key=lambda t: (abs(t-center), t)):
            mask = tuple(100*m > cutoff*d for m, d in values)
            representatives.setdefault(mask, [cutoff, 0])[1] += 1
        return representatives

    early = [_features(a) for a, _, _ in cases]
    middle = [_features(b) for _, b, _ in cases]
    earnings = [(0, sum(b), sum(b+c)) for _, b, c in cases]
    u0, w0, v0 = gate
    admission = votes(early, u0)
    rows = []
    covered = 0
    for w in range(101):
        combined = [tuple(w*x+(100-w)*y for x, y in zip(a, b))
                    for a, b in zip(early, middle)]
        for kept, (v, nv) in votes(combined, v0).items():
            for entered, (u, nu) in admission.items():
                covered += nv*nu
                returns = [pay[int(start)*(1+int(end))]
                           for start, end, pay in zip(entered, kept, earnings)]
                if [u, w, v] == gate:
                    original = returns
                distance = [abs(u-u0), abs(w-w0), abs(v-v0)]
                rows.append(((-sum(returns), max(distance), sum(distance), u, w, v), returns))
    best = min(key for key, values in rows if all(new >= old for new, old in zip(values, original)))
    return list(best[-3:]), covered


class LineageRepairTest(TestCase):
    def test_insufficient_history_and_constant_values(self):
        gate = [0, 50, 0]
        event = ([1]*16, [-1]*16, [3]*16)
        for history in ([], [event]):
            result = propose(gate, history)
            self.assertEqual(result, gate)
            self.assertIsNot(result, gate)
        # At w=50 the review is tied. Both spreads are zero, so changing
        # only v cannot turn the withdrawal into an acceptance.
        self.assertEqual(propose(gate, [event, event]), [0, 51, 0])
        indifferent = ([0]*16, [0]*16, [0]*16)
        self.assertEqual(propose([-99, 11, 77], [indifferent]*3), [-99, 11, 77])

    def test_first_failure_and_tied_distances(self):
        event = ([0, 2]*8, [1]*16, [1]*16)
        self.assertEqual(propose([100, 50, 0], [event]*2), [99, 50, 0])
        event = ([-1, 1]*8, [3]*16, [1]*16)
        self.assertEqual(propose([0, 50, 0], [event]*2), [-1, 50, 0])
        # Both w=51 and v=-1 work. Lexicographic order prefers w=50.
        event = ([3, -1]*8, [1, -3]*8, [5]*16)
        self.assertEqual(propose([0, 50, 0], [event]*2), [0, 50, -1])
        # A strict tie even at u=-100 must never be admitted.
        event = ([-2, 0]*8, [5]*16, [3]*16)
        self.assertEqual(propose([4, 0, 0], [event]*2), [4, 0, 0])

    def test_per_case_protection_blocks_aggregate_gain(self):
        gate = [0, 50, 0]
        good = ([-1, 1]*8, [100]*16, [20]*16)
        bad = ([-1, 1]*8, [-1]*16, [-1]*16)
        self.assertEqual(propose(gate, [good, bad]), gate)
        self.assertEqual(propose(gate, [bad, good, good]), gate)

    def test_exact_integer_oracle_and_no_mutation(self):
        rng = Random(3010)
        for i in range(8):
            gate = [rng.randint(-100, 100), rng.randrange(101), rng.randint(-100, 100)]
            cases = [tuple([rng.randrange(-25, 26) for _ in range(16)] for _ in range(3))
                     for _ in range(2+i % 2)]
            before = deepcopy((gate, cases))
            expected, covered = _oracle(gate, cases)
            self.assertEqual(covered, 4_080_501)
            self.assertEqual(propose(gate, cases), expected)
            self.assertEqual(propose(gate, cases[::-1]), expected)
            self.assertEqual(before, (gate, cases))

    def test_invalid_inputs(self):
        good = ([0]*16, [0]*16, [0]*16)
        for gate in ([0, -1, 0], [1, 101, 1], [True, 12, 3], [0, 1], [0, 0, -101]):
            with self.assertRaises(ValueError):
                propose(gate, [])
        for history in ([good]*4, [good[:2]], [([0]*16, [0]*15, [0]*16)], [(good[0], good[1], [1.0]*16)]):
            with self.assertRaises(ValueError):
                propose([0, 50, 0], history)
