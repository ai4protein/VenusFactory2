"""Count-only tests for bounded review adaptation."""
from dataclasses import replace
from fractions import Fraction
from itertools import combinations, permutations
from random import Random
import unittest

from agent.scientist.evidence_lab.review_adaptation import (
    Packet, SCALE, Window, choices, expected, fit, pooled,
)

ZERO = (0, 0, 0)
LEAD = (1, 0, 0)


def synthetic(seed, groups=3):
    r = Random(seed)

    def one():
        n = r.randrange(6)
        return Window(r.randrange(-n, n+1, 2), n, r.randrange(-n, n+1, 2))

    return Packet(seed, tuple(tuple(tuple(one() for _ in range(4)) for _ in range(4))
                              for _ in range(groups)), 5)


def paths(panel, policies):
    """Enumerate nested subsets independently, weighting ties at each branch."""
    def visit(active, j):
        if j == 3:
            return Fraction(0)
        score = {
            i: sum(w*x for row in panel[i][:j+1] for w, x in zip(policies[j], row.features()))
            for i in active
        }
        legal = [
            chosen for chosen in combinations(active, (4, 2, 1)[j])
            if min(score[i] for i in chosen) >= max(score[i] for i in active if i not in chosen)
        ]
        return sum(sum(panel[i][j+1].gain for i in chosen) + visit(chosen, j+1)
                   for chosen in legal)/len(legal)
    return visit(tuple(range(8)), 0)


class Decisions(unittest.TestCase):
    def test_impossible_windows(self):
        for args in [(1, 2, 0), (0, 2, 1), (0, -2, 2), (4, 2, 0), (1, 1, False), (1, 1.0, 1)]:
            with self.assertRaises(ValueError):
                Window(*args)

    def test_choices_are_only_for_visible_offers(self):
        prefix = tuple(row[:1] for row in synthetic(1).strata[0]+synthetic(2).strata[0])
        self.assertEqual(len(choices(prefix, 0, ZERO)), 70)
        for bad, gate in [(prefix[:7], 0), (prefix, 1), (prefix, True), (prefix, 3),
                          (prefix[:7]+(prefix[7]*2,), 0)]:
            with self.assertRaises(ValueError):
                choices(bad, gate, LEAD)
        with self.assertRaises(ValueError):
            choices(prefix, 0, (1, 0, True))

    def test_conditional_boundary_ties(self):
        weights = ((0, 1, 0), (0, 0, 1), (0, 1, 0))
        panel = [(Window(0, 4, 0), Window(10, 10, 4), Window(2, 2, 0), Window(0, 0, 0))]
        panel.extend((Window(0, 2, 0), Window(2*i, 10, 2*int(i == 1)),
                      Window(6*i, 24, 0), Window(2*i, 10, 0)) for i in range(1, 5))
        panel += [(Window(0, 0, 0),)*4]*3
        panel = tuple(panel)
        self.assertEqual(paths(panel, weights), expected(panel, weights))
        self.assertEqual(expected(panel, weights), expected(panel[::-1], weights))

    def test_exhaustive_payoff_reference(self):
        for i in range(8):
            panel = synthetic(i).strata[0]+synthetic(50+i).strata[0]
            for weights in [(LEAD,)*3, (ZERO, ZERO, LEAD), (ZERO, (4, -1, 2), (0, 0, -1))]:
                self.assertEqual(expected(panel, weights), paths(panel, weights))

    def test_uniform_assignment_margins(self):
        panel = synthetic(12).strata[0]+synthetic(55).strata[0]
        per_gate = [Fraction(k, 8)*sum(row[j].gain for row in panel)
                    for j, k in enumerate((4,2,1), 1)]
        self.assertEqual(expected(panel, (ZERO,)*3), sum(per_gate))
        self.assertEqual(expected(((Window(4,4,0),)+(Window(0,0,0),)*3,)*8, (LEAD,)*3), 0)
        self.assertEqual(expected(((Window(2,2,0),)*4,)*8, (LEAD,)*3), 14)


class Calibration(unittest.TestCase):
    def test_insufficient_or_repeated_history(self):
        p, q = synthetic(0), synthetic(1)
        for past in [(), [p], (p,p), (p,replace(q, slots=7)), (p,synthetic(2,2))]:
            with self.assertRaises(ValueError):
                fit(past)
        with self.assertRaises(ValueError):
            replace(p, slots=1)
        for bad in (p, q, synthetic(4, 1), replace(synthetic(5), slots=6)):
            with self.assertRaises(ValueError):
                fit((p,q)).adapt(bad)

    def test_centering_and_permutations(self):
        h = synthetic(3)
        original = list(h.rows())
        for permutation in permutations(range(4)):
            changed = list(h.rows(order=permutation))
            for start in range(0,len(changed),4):
                xs, ys = zip(*changed[start:start+4])
                self.assertAlmostEqual(sum(ys), 0)
                for column in zip(*xs):
                    self.assertAlmostEqual(sum(column), 0)
                for i in range(4):
                    self.assertEqual(xs[i], original[start+i][0])
                    self.assertEqual(ys[i], original[start+permutation[i]][1])
        for bad in [(0,1,1,2), (False,1,2,3), (1,2)]:
            with self.assertRaises(ValueError):
                list(h.rows(order=bad))

    def test_first_update_is_identity(self):
        p, h = synthetic(45), synthetic(46)
        u = fit((p,))
        self.assertEqual(u.prior, ZERO)
        self.assertEqual(u.adapt(h), pooled((h,)))
        self.assertEqual(tuple(u.coefficients), (0.0,)*12)

    def test_inner_exact_solution(self):
        # One effective feature, 3 gates * 4 observations with x^2=4.
        panel = tuple((Window(i, 2, 0),)*4 for i in (-2,2,-2,2))
        h = Packet(4, (panel,), 2)
        self.assertEqual(pooled((h,)), (round(SCALE*48/56),0,0))
        self.assertEqual(fit((replace(h,key=2),)).adapt(h,(1,0,3,2)), (-round(SCALE*48/56),0,0))

    def test_outer_stationary_equations(self):
        past = tuple(synthetic(i) for i in range(5))
        learned = fit(past)
        c = learned.coefficients
        gradient = [8*z for z in c]
        # Use the public rounded inner weights and tolerate their quantization.
        for previous, nxt in zip(past,past[1:]):
            b = [v/SCALE for v in pooled((previous,))]
            for x,y in nxt.rows():
                basis = list(x)+[xi*bj for xi in x for bj in b]
                r = sum(z*t for z,t in zip(c,basis))+sum(z*t for z,t in zip(x,b))-y
                for i,xi in enumerate(basis):
                    gradient[i] += xi*r
        self.assertLess(max(map(abs,gradient)),1e-4)
        self.assertNotEqual(learned.adapt(synthetic(6)),fit(past[::-1]).adapt(synthetic(6)))
        self.assertNotEqual(learned.adapt(synthetic(6)),learned.prior)

    def test_identity_control_retains_same_intercept(self):
        h = synthetic(7)
        rule = fit(tuple(synthetic(i) for i in range(4)))
        fixed = rule.unchanged_gain()
        self.assertEqual(rule.prior, fixed.prior)
        self.assertEqual(fixed.coefficients[3:], (0.0,)*9)
        expected_sum = tuple(x+y for x,y in zip(rule.prior, pooled((h,))))
        for x, y in zip(fixed.adapt(h), expected_sum):
            self.assertLessEqual(abs(x-y), 1)
        self.assertNotEqual(fixed.adapt(h), rule.adapt(h))
        first = fit((synthetic(3),))
        self.assertEqual(first, first.unchanged_gain())

    def test_permutation_means_before_rounding_tolerance(self):
        h = synthetic(72)
        rule = fit((synthetic(73),))
        orders = list(permutations(range(4)))
        shifts = [p for p in orders if all(i != j for i,j in enumerate(p))]
        self.assertEqual(len(shifts), 9)
        for group, multiplier in [(orders,0), (shifts,-1/3)]:
            for values, baseline in zip(zip(*(rule.adapt(h,p) for p in group)),rule.adapt(h)):
                self.assertLessEqual(abs(sum(values)/len(group) - multiplier*baseline), 1)

    def test_blind_removes_visible_correctness(self):
        history = tuple(synthetic(i) for i in range(3))
        h = synthetic(10)
        rule = fit(history, blind=True)
        self.assertEqual(rule.prior[0], 0)
        self.assertEqual(rule.adapt(h)[0], 0)
        self.assertTrue(all(x[0]==0 for x, _ in h.rows(blind=True)))


if __name__ == "__main__":
    unittest.main()
