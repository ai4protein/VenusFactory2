"""Hand-solved examples for the standalone convex certificate checker."""
from copy import deepcopy
from fractions import Fraction as Q
from hashlib import sha256
from itertools import combinations
import json
import unittest

from audit_hull import verify


def window(*examples):
    """Synthetic probabilities in tenths, with zero outcomes."""
    rows = [[x*100_000 for x in row] for row in examples]
    errors = [sum(r[i]**2 for r in rows) for i in range(7)]
    distances = [sum((r[i]-r[j])**2 for r in rows) for i, j in combinations(range(5), 2)]
    return dict(n=len(rows), errors=errors, distances=distances)


def weights(n, shares):
    return [str(shares.get(i, 0)) for i in range(n)]


def wave(values, joint, b, c):
    keys = ("fixed", "single", "flex", "free", "eb")
    return dict(zip(keys, map(str, values), strict=True), flex_weights=weights(9, joint),
                free_weights=[weights(5, b), weights(5, c)])


def digest(data):
    wire = json.dumps(data, separators=(",", ":"), sort_keys=True)+"\n"
    return sha256(wire.encode()).hexdigest()


def fixture():
    flat = window((5, 5, 5, 5, 5, 1, 6))
    lone = window((5, 0, 5, 5, 5, 5, 1))
    complementary = window((5, 0, 8, 0, 8, 5, 0), (5, 8, 0, 8, 0, 5, 0))
    trial = window((5, 0, 9, 5, 5, 5, 2))
    audit = window(*[(5, 9, 0, 5, 5, 5, 5)]*3)
    windows = [deepcopy(flat) for _ in range(20)]
    windows[6:8] = [lone, lone]
    windows[10:12] = [complementary, complementary]
    windows[14:16] = [trial, audit]
    # First candidate dominates when given a full share.
    a = wave((Q(4375, 4), 2500, 2500, 2500, 2400), {2: 1}, {1: 1}, {1: 1})
    # All individual candidates lose to q, but a mixture is strictly better.
    split = {1: Q(1, 2), 2: Q(1, 2)}
    b = wave((900, 0, 900, 900, 2500), {2: Q(1, 2), 4: Q(1, 2)}, split, split)
    # Mix withdrawal on 1 with retention on 2. The loss in raw units is
    # (0.81*(1-t)^2+0.25*t^2)/2. Its unique minimum on this edge is t=81/106.
    c = wave((Q(2675, 4), 1250, Q(81875, 53), 2500, 1050),
             {1: Q(81, 106), 4: Q(25, 106)}, {1: 1}, {2: 1})
    # Identical residuals allow coincident vertices and nonunique witnesses.
    d = wave((0, 0, 0, 0, -1100), {i: Q(1, 9) for i in range(9)}, {4: 1}, {0: 1})
    bank = {"panels": [dict(windows=windows)]}
    return bank, {"source": digest(bank), "panels": [[a, b, c, d]]}


class HullTests(unittest.TestCase):
    def test_both_orderings_and_independent_windows(self):
        bank, report = fixture()
        self.assertEqual(verify(bank, report), dict(panels=1, waves=4, certificates=12))
        bank["panels"].append(deepcopy(bank["panels"][0]))
        report["panels"].append(deepcopy(report["panels"][0]))
        report["source"] = digest(bank)
        self.assertEqual(verify(bank, report)["waves"], 8)

    def test_alternate_minimizers(self):
        bank, report = fixture()
        d = report["panels"][0][3]
        d.update(flex_weights=weights(9, {0: 1}), free_weights=[weights(5, {0: 1})]*2)
        verify(bank, report)

    def test_gradient_violations_even_with_consistent_values(self):
        bank, report = fixture()
        c = report["panels"][0][2]
        # The scalar objective and all nesting inequalities still hold.
        c.update(flex="1250", flex_weights=weights(9, {1: 1}))
        with self.assertRaisesRegex(ValueError, "joint gradient"):
            verify(bank, report)
        bank, report = fixture()
        c = report["panels"][0][2]
        c["free_weights"][0] = weights(5, {0: Q(1, 2), 1: Q(1, 2)})
        c["free"] = str(Q(4375, 2))
        with self.assertRaisesRegex(ValueError, "trial gradient"):
            verify(bank, report)
        bank, report = fixture()
        c = report["panels"][0][2]
        c["free_weights"][1] = weights(5, {0: 1})
        with self.assertRaisesRegex(ValueError, "audit gradient"):
            verify(bank, report)

    def test_all_objectives_are_exact(self):
        for key in ("fixed", "single", "flex", "free", "eb"):
            bank, report = fixture()
            a = report["panels"][0][0]
            a[key] = str(Q(a[key])+Q(1, 10**30))
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "objective"):
                verify(bank, report)

    def test_reject_illegal_or_inexact_weights(self):
        for values in (weights(9, {0: 2, 1: -1}), weights(9, {}), ["1"], ["1/9"]*8,
                       [True]+["0"]*8, ["1.0"]+["0"]*8, ["1/0"]+["0"]*8):
            bank, report = fixture()
            report["panels"][0][3]["flex_weights"] = values
            with self.subTest(values=values), self.assertRaises(ValueError):
                verify(bank, report)

    def test_binding_and_shape(self):
        bank, report = fixture()
        bank["panels"][0]["windows"][0]["n"] += 1
        with self.assertRaisesRegex(ValueError, "digest"):
            verify(bank, report)
        bank, report = fixture()
        report["panels"][0].pop()
        with self.assertRaises(ValueError):
            verify(bank, report)
        bank, report = fixture()
        report["panels"][0].reverse()
        with self.assertRaises(ValueError):
            verify(bank, report)

    def test_reject_inconsistent_moments_before_optimization(self):
        for distance in (1, 2, 600_000_000_000):
            bank, report = fixture()
            # Three coincident points cannot have one nonzero pair distance.
            bank["panels"][0]["windows"][18]["distances"][0] = distance
            report["source"] = digest(bank)
            with self.subTest(distance=distance), self.assertRaises(ValueError):
                verify(bank, report)


if __name__ == "__main__":
    unittest.main()
