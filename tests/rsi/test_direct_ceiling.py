"""Synthetic exhaustive equivalence and numerical checks for supervisor ceilings."""
from collections import Counter
from itertools import product
import json
from random import Random
import unittest

from scripts.evidence_lab import direct_ceiling as bound, direct_transfer as tr


def exhaustive(sample, gates, weights, cuts):
    losses = []
    for gate, weight, cut in product(gates, weights, cuts):
        cost = 0
        for (_, a, b, c), n in sample.items():
            verdict = tr.policy.verdict([gate, weight, cut], a, b)
            cost += n*(max(b, 0)+max(c, 0)-(verdict != "reject")*b-(verdict == "accept")*c)
        losses.append(cost)
    return min(losses)


def fixture(amount=60):
    # Source 1 continues after a negative historical signal. Source 2 withdraws.
    # Their A,B signals coincide but C gains have equal size and opposite signs.
    old = dict(rule=[0, 0, 0, 50, 0, 0, 0])
    keep = dict(rule=[0, -1, 0, 100, 0, -1, 0])
    prior = dict(rule=[0, -1, 0, 100, 100, 0, 0])
    offers, checkpoints = {}, {}
    for c in range(1, 7):
        offers[str(c)] = []
        for arm in ("learn", "fixed", "reset", "state"):
            checkpoints[f"{c}-{arm}"] = [dict(judge=[0, 50, 0]) for _ in range(6)]
            for g in range(2, 6):
                change = keep if c == 1 else prior if c == 2 else old
                offers[str(c)].append(dict(path=c, arm=arm, generation=g, parent=old,
                                           challenger=change, action="reject" if c <= 2 else "failed"))
    groups = [Counter({(1, 0, 50, 50): 144}), Counter({(1, 0, 0, 0): 144}),
              Counter({(-1, 0, -2*amount, 4*amount): 144}), Counter({(1, 0, 20, 20): 144})]
    fits = dict(checkpoints=checkpoints, offers=offers, controls={})
    return fits, groups


def original(fits, groups):
    _, banks = tr._donors(fits, groups)
    losses, _, _, relaxed = tr._evaluate(fits, banks, True)
    return dict(supervisor=losses, upper=dict(supervisor=relaxed))


class SupervisorCeiling(unittest.TestCase):
    def test_random_weighted_frontiers_equal_exhaustive_search(self):
        rng = Random(625)
        grids = [(range(-2, 3), range(101), range(-3, 4)),
                 (range(-5, 1), range(31, 38), range(-5, -1)),
                 (range(1, 4), range(97, 101), range(3, 6))]
        for grid in grids:
            for _ in range(3):
                sample = Counter()
                for _ in range(25):
                    sample[0, rng.randint(-7, 7), rng.randint(-9, 9), rng.randint(-100, 100)] += rng.randint(1, 5)
                with self.subTest(grid=grid):
                    self.assertEqual(bound._minimum(sample, *grid), exhaustive(sample, *grid))

    def test_strict_boundaries_empty_gate_and_forced_negative_reward(self):
        # All gates permit and all cuts continue. Zero is not an attainable reward.
        self.assertEqual(bound._minimum(Counter({(0, 101, 101, -1000): 2})), 2000)
        # Even the lowest gate refuses exactly -100.
        self.assertEqual(bound._minimum(Counter({(0, -100, 100, 100): 3})), 600)
        # A higher gate refusing everything can be strictly preferable.
        self.assertEqual(bound._minimum(Counter({(0, 0, -100, -50): 3})), 0)
        for w in (0, 1, 49, 50, 51, 99, 100):
            for k in (-2, -1, 0, 1, 2):
                grid = range(-3, -2), range(w, w+1), range(k, k+1)
                sample = Counter({(0, -1, -2, 11): 3, (0, 1, 2, -15): 4, (0, k, k, 2): 7})
                self.assertEqual(bound._minimum(sample, *grid), exhaustive(sample, *grid))

    def test_shared_and_independent_optima_and_strict_margin(self):
        fits, groups = fixture()
        result = bound.analyse(fits, groups, original(fits, groups))
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        self.assertEqual(result["grid_size"], 201*201*101)
        self.assertEqual((result["opportunities"], result["triples"], result["remainder"]), (480, 1, 1))
        self.assertEqual(result["failed_donor_slots"], 64)
        self.assertEqual(result["by_path"]["1"]["failed_offers_per_triple"], 64)
        self.assertEqual(result["by_path"]["6"]["failed_offers_per_triple"], 48)
        self.assertEqual(result["future_pp"], 0)
        self.assertEqual(result["floor_pp"], 4*16*60/(480*200))
        self.assertEqual(result["independent"]["cost"], 4*16*60)
        self.assertEqual(result["shared"]["cost"], 5*16*60)
        for k in ("g0", "g1", "reset", "state", "all"):
            self.assertEqual(result["independent"]["max_gain_pp"][k], .01)
            self.assertFalse(result["independent"]["can_exceed_0_01_pp"][k])
            self.assertEqual(result["shared"]["max_gain_pp"][k], 0)
        self.assertFalse(result["independent"]["can_clear_all"])
        self.assertNotIn("judge", json.dumps(result))
        fits, groups = fixture(61)
        result = bound.analyse(fits, groups, original(fits, groups))
        self.assertTrue(result["independent"]["can_clear_all"])
        self.assertFalse(result["shared"]["can_clear_all"])

    def test_unconditional_policy_need_not_belong_to_threshold_family(self):
        fits, groups = fixture(0)
        groups[0] = Counter({(1, 0, -100, -100): 144})
        groups[1] = Counter({(1, 0, 100, 100): 144})
        result = bound.analyse(fits, groups, original(fits, groups))
        self.assertLess(result["independent"]["max_gain_pp"]["all"], 0)
        self.assertGreater(result["independent"]["loss_pp"], result["floor_pp"])

    def test_reject_changed_floor_references_or_missing_offers(self):
        fits, groups = fixture()
        before = original(fits, groups)
        before["upper"]["supervisor"]["floor"] += 1
        with self.assertRaisesRegex(ValueError, "floor mismatch"):
            bound.analyse(fits, groups, before)
        before = original(fits, groups)
        before["supervisor"]["state"]["2"][5][0] += .01
        with self.assertRaisesRegex(ValueError, "Reference mismatch"):
            bound.analyse(fits, groups, before)
        with self.assertRaisesRegex(ValueError, "complete triple"):
            bound.analyse(fits, groups[:2], before)
        fits["offers"]["1"].pop()
        with self.assertRaisesRegex(ValueError, "donor slot"):
            bound.analyse(fits, groups, before)


if __name__ == "__main__":
    unittest.main()
