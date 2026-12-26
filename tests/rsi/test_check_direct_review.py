"""Realistic paired shapes and negative tests without new article or model data."""
from copy import deepcopy
from fractions import Fraction
from random import Random
from unittest import TestCase

from scripts.evidence_lab import check_direct_review as independent, direct_statistics
from scripts.evidence_lab import direct_transfer as primary


def artificial(rng, topics):
    return [dict(topic=i, reviews=[[[rng.randrange(11)*1000 for _ in range(16)] for _ in range(9)]
                                  for _ in range(6)]) for i in range(1, topics+1)]


def histories(rng):
    policy = primary.policy
    ledger = {}
    for c in independent.PATHS:
        first = dict(seed=[0, -100, 0, 30, 200, -5, 100], axis=[30, 100, 5, 5, 100, 30, 5], judge=[1, 50, -3])
        for i, arm in enumerate(policy.ARMS):
            path = ledger[f"{c}-{arm}"] = []
            for g in range(5):
                before = policy.parent(path, arm)
                program = first if not g else dict(seed=[100, 7, -3, 38, 312, 6, 5],
                    axis=[rng.randint(-20, 20) for _ in range(7)], judge=[3, 20+i, 1-g])
                action = "initialize" if not g else ("accept", "rollback", "reject", "failed")[(c+g+i) % 4]
                retained = program if action in ("initialize", "accept") else before
                if arm == "fixed":
                    retained = dict(retained, judge=policy.OUTER)
                path.append(dict(before=before, proposed=program if action != "failed" else None,
                                 retained=retained, action=action, error="timeout" if action == "failed" else None))
    return ledger


class CheckDirect(TestCase):
    @classmethod
    def setUpClass(cls):
        rng = Random(367)
        data = {y: artificial(rng, 89) for y in (2024, 2025)}
        cls.prior, cls.train = independent.historical(data)
        cls.ledger = histories(rng)
        from collections import Counter
        cls.fits = primary.fit(cls.ledger, Counter(cls.train))
        cls.bank = independent.check_fits(cls.ledger, cls.fits, cls.train)
        cls.rows = artificial(rng, 7)
        cls.report = primary.assess(2016, cls.rows, dict(prior=cls.prior), cls.fits)

    def test_independent_pass_and_intervals(self):
        verified = independent.verify(2016, self.rows, self.prior, self.bank, self.fits, self.report)
        self.assertEqual(verified["verified"], 36*(17*7+6*2))
        statistics = direct_statistics.evaluate(self.report)
        self.assertEqual(independent.verify_statistics(self.report, statistics), 15)
        self.assertFalse(statistics["criteria"]["support"])
        statistics["ranking"]["contrasts"]["common_g1"]["adjusted"][0] -= .001
        with self.assertRaises(ValueError):
            independent.verify_statistics(self.report, statistics)

    def test_tampered_cell(self):
        bad = deepcopy(self.report)
        bad["supervisor"]["state"]["3"][3][1] += 1e-4
        with self.assertRaises(ValueError):
            independent.verify(2016, self.rows, self.prior, self.bank, self.fits, bad)

    def test_fitted_rule_and_supplier_cannot_be_swapped(self):
        bad = deepcopy(self.fits)
        bad["offers"]["1"][0]["parent"]["rule"][3] += 1
        with self.assertRaises(ValueError):
            independent.check_fits(self.ledger, bad, self.train)
        self.assertEqual(round(Fraction(144, 288)), 0)
        self.assertEqual(round(Fraction(-432, 288)), -2)
