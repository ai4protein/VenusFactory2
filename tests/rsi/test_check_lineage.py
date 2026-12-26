"""Synthetic cases with hand-computed decisions. No primary scorer imports."""
from copy import deepcopy
from unittest import TestCase

from scripts.evidence_lab import check_lineage as check


def vector(*entries):
    return list(entries) + [0]*(16-len(entries))


def unit(n, index, sign=1):
    z = [0]*n
    z[index] = sign
    return z


def setup_case():
    rule = dict(generate=unit(8, 4), mass=[100, 0, 0, 0],
                trial=[0]*8, review=[0]*9, gate=[0, 50, 0])
    return rule, vector(10, 9, 5, 6), [[vector() for _ in range(9)] for _ in range(6)]


class GroupReplayTest(TestCase):
    def test_three_actions_and_weighted_credit(self):
        rule, _, block = setup_case()
        prior = vector(100, 200, 200)
        rule["mass"] = [40, 30, 20, 10]
        block[0][:3] = [vector(1, 2, 3, 4), vector(10, 20, 30, 40), vector(400, 300, 200, 100)]
        for trial, review, action, credit in [(0, 1, "R", 32000), (1, 0, "W", 33000),
                                              (1, 1, "A", 23000)]:
            rule["trial"][-1], rule["review"][-1] = trial, review
            before = deepcopy((rule, prior, block))
            rows = check.replay(rule, prior, block)
            self.assertEqual((rule, prior, block), before)
            self.assertEqual(len(rows), 18)
            self.assertEqual(rows[0], [vector(0, 100), vector(10, 20, 30, 40),
                                       100, 1000, -10000, action, credit])
            self.assertEqual(rows[1][0], rows[0][int(action == "A")])
            # X is tied in the next segment. Prior and then index break ties.
            self.assertEqual(rows[1][1], vector(20, 40, 30, 10))
            self.assertEqual(rows[3][0], rows[1][1] if action == "A" else vector(0, 100))

    def test_group_and_query_memory(self):
        rule, prior, block = setup_case()
        block[0][0] = vector(0, 30)
        block[0][2] = vector(0, 0, 12)
        for i, next_offer, after_boundary in [
                (0, vector(100), vector(100)),
                (1, vector(0, 100), vector(0, 100)),
                (2, vector(0, 100), vector(100)),
                (3, vector(0, 0, 100), vector(100))]:
            rule["generate"] = unit(8, i)
            rows = check.replay(rule, prior, block)
            self.assertEqual(rows[1][1], next_offer)
            self.assertEqual(rows[3][1], after_boundary)
        # The first six pools have column totals of 9 and 12. Both means
        # become 2, so the higher-prior column wins.
        block[0][0] = vector(0, 9)
        rule["generate"] = unit(8, 2)
        self.assertEqual(check.replay(rule, prior, block)[2][1], vector(0, 100))

    def test_context_projections_and_strict_gate(self):
        rule, prior, block = setup_case()
        block[0][0] = vector(0, 100)
        block[0][1] = vector(101)
        rule["trial"], rule["review"] = unit(8, 3), unit(9, 3)
        rule["trial"][-1], rule["review"][4] = -1, 1
        first = lambda: check.replay(rule, prior, block)[0]
        self.assertEqual(first()[5], "R")  # Exactly 10000 after projection.
        block[0][0][1] = 101
        self.assertEqual(first()[5], "W")  # X + Y is zero.
        block[0][0][1] = 102
        self.assertEqual(first()[5], "A")
        rule["trial"] = unit(8, 0)
        self.assertEqual(first()[5], "R")
        rule["trial"] = unit(8, 0, -1)
        self.assertEqual(first()[5], "A")
        for i in (1, 2):
            block[0][0] = block[0][3] = vector(0, 220)
            block[1][0] = vector(0, 220)
            rule["trial"] = unit(8, i)
            rule["review"] = unit(9, i, -1)
            rows = check.replay(rule, prior, block)
            self.assertEqual(rows[0][5], "R")
            self.assertEqual(rows[1][5], "W")
            self.assertEqual(rows[3][5], "W" if i == 1 else "R")

    def test_error_vector_branch_and_denominator(self):
        for position, branch in enumerate("RAW"):
            rule, prior, block = setup_case()
            rule["generate"][5+position] = 1
            rule["trial"][-1] = int(branch != "R")
            rule["review"][-1] = int(branch == "A")
            block[0][0] = vector(0, 12)
            block[0][2] = vector(6, 0, 15) if branch == "A" else vector(0, 12, 15)
            rows = check.replay(rule, prior, block)
            self.assertEqual(rows[0][5], branch)
            self.assertEqual(rows[1][1], vector(0, 0, 100))
            self.assertEqual(rows[3][1], vector(0, 0, 100))
            # Using a different branch cannot expose that error.
            rule["generate"][5+position] = 0
            rule["generate"][5+(position+1) % 3] = 1
            self.assertEqual(check.replay(rule, prior, block)[1][1], vector(100))
        for sign in (-1, 1):
            rule, prior, block = setup_case()
            rule["generate"][5] = sign
            block[0][0] = vector(0, 15, 10 if sign < 0 else 0)
            block[0][2] = vector(0, 15, 10 if sign > 0 else 0)
            block[0][6] = vector(0, 0, 0, 2)
            rows = check.replay(rule, prior, block)
            self.assertEqual(rows[1][1], vector(0, 0, 100))
            # One error and one tie give +/-10/4 rounded to +/-2.
            self.assertEqual(rows[2][1], vector(0, 0, 0, 100))

    def test_signed_scalar_repairs(self):
        rule, prior, block = setup_case()
        rule["trial"][4], rule["trial"][-1] = 1, -1
        block[0][0], block[0][2] = vector(0, 100), vector(0, 301)
        self.assertEqual(check.replay(rule, prior, block)[1][5], "W")
        # A tie adds to the denominator. The next positive error now gives
        # exactly 40000/4 and cannot pass the threshold.
        block[0][2] = vector()
        block[0][3], block[0][5] = vector(0, 100), vector(0, 400)
        self.assertEqual(check.replay(rule, prior, block)[2][5], "R")
        rule["trial"] = unit(8, -1)
        for i, start, finish in [(6, "A", "W"), (7, "W", "A")]:
            rule["review"] = unit(9, i)
            rule["review"][-1] = 1 if start == "A" else -1
            block[0][2] = vector(301) if start == "A" else vector(0, 301)
            rows = check.replay(rule, prior, block)
            self.assertEqual((rows[0][5], rows[1][5]), (start, finish))

    def test_future_values_do_not_change_earlier_choices(self):
        rule, prior, block = setup_case()
        rule["generate"] = [1]*8
        rule["trial"], rule["review"] = unit(8, 3), unit(9, 4)
        block[0][:3] = [vector(0, 500), vector(0, 100), vector()]
        first = check.replay(rule, prior, block)
        # The accepted offer reads column 1. Perturb both the earned credit
        # and the sign of the retrospective comparison.
        block[0][2] = vector(10000, 250)
        block[-1][-1] = [10000]*16
        changed = check.replay(rule, prior, block)
        self.assertEqual(first[0][:4], changed[0][:4])
        self.assertEqual(first[0][5], changed[0][5])
        self.assertNotEqual(first[0][6], changed[0][6])
        block[0][1] = vector(10000)
        revised = check.replay(rule, prior, block)
        self.assertEqual(changed[0][:3], revised[0][:3])
        self.assertEqual(revised[0][5], "W")

    def test_invalid_inputs(self):
        for mutate in (lambda r, p, g: r.update(mass=[30, 40, 20, 10]),
                       lambda r, p, g: r.update(mass=[40, 30, 20, 9]),
                       lambda r, p, g: r["trial"].pop(),
                       lambda r, p, g: r["review"].__setitem__(0, 101),
                       lambda r, p, g: r["generate"].__setitem__(1, True),
                       lambda r, p, g: p.pop(),
                       lambda r, p, g: g.pop(),
                       lambda r, p, g: g[-1].pop(),
                       lambda r, p, g: g[-1][-1].__setitem__(2, -1)):
            inputs = setup_case()
            mutate(*inputs)
            with self.assertRaises(ValueError):
                check.replay(*inputs)


class ExternalGateTest(TestCase):
    def test_mad_and_strict_boundaries(self):
        # Mean 1 and MAD 2. Trial threshold 50 ties exactly.
        a = [-1, 3]*8
        self.assertEqual(check.gate([50, 0, -100], a, [9]*16), "R")
        self.assertEqual(check.gate([49, 100, 50], a, [9]*16), "W")
        self.assertEqual(check.gate([49, 100, 49], a, [-9]*16), "A")
        self.assertEqual(check.gate([49, 0, 0], a, [-1]*16), "W")
        self.assertEqual(check.gate([0, 50, 0], a, [-1]*16), "W")
        self.assertEqual(check.gate([-51, 50, -1], [-3, 1]*8, a), "A")
        self.assertEqual(check.gate([-100, 50, 0], [0]*16, a), "R")

    def test_preserve_subunit_and_large_signed_values(self):
        x = 10**24
        self.assertEqual(check.gate([0, 50, 0], [x]*16, [-x]*15 + [1-x]), "A")
        self.assertEqual(check.gate([0, 50, 0], vector(1), [0]*16), "A")
        for spec, a in (([0, -1, 0], vector()), ([101, 1, 0], vector()),
                        ([0, 50, 0], [0]*15), ([0, 1, True], vector())):
            with self.assertRaises(ValueError):
                check.gate(spec, a, vector())
