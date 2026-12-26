"""Matched offers, information boundaries, loss decomposition and source integrity."""
from collections import Counter
import copy
from unittest import TestCase
from unittest.mock import patch

from scripts.evidence_lab import review_transfer as t
from scripts.evidence_lab import check_review_transfer as independent


def paths():
    return {f"{c}-{arm}": [dict(retained=dict(t.policy.INITIAL, seed=[50, 0 if g < 3 else 120],
                                               direction=[10*c, 7])) for g in t.G if g]
            for c in t.CHAINS for arm in t.policy.ARMS}


def sources():
    bank = {}
    for c in t.CHAINS:
        for arm in ("active", "frozen", "state"):
            bank[f"{c}-{arm}"] = [
                dict(before=t.trial.ZERO, proposal=None if g == 2 else dict(t.trial.ZERO, gate=10000),
                     error="timeout" if g == 2 else None,
                     slot=f"g{g}-c{c}-"+("shared" if g == 1 else arm)) for g in range(1, 6)]
    return bank


class ReviewTransferTests(TestCase):
    def test_bank_includes_failed_and_coincident_slots(self):
        bank = sources()
        _, by_c = t.offers(bank)
        for pairs in by_c.values():
            self.assertEqual(pairs.total(), 13)
            self.assertEqual(sum(n for (a, b), n in pairs.items() if a == b), 3)
        bank["1-frozen"][0]["proposal"] = t.trial.ZERO
        with self.assertRaises(ValueError):
            t.offers(bank)

    def test_cost_conservation_including_refusals(self):
        sample = Counter({(0, 7, 5): 3, (1, -3, 4): 2, (1, 0, -9): 5, (1, 0, 0): 7})
        kept = [False, False, True, True]
        cost = t.components(sample, kept)
        self.assertEqual([cost[k] for k in t.trial.ERRORS], [21, 15, 6, 45, 8])
        self.assertEqual(cost["tried"], 14)
        diff = t.changes(sample, [False, True, False, False], kept)
        self.assertEqual(diff, dict(saved=53, lost=0, changed=14, nonzero=7))
        with self.assertRaises(ValueError):
            t.components(sample, [True]*4)

    def test_transfer_disjoint_fit_and_independent_reconstruction(self):
        history, bank = paths(), sources()
        pools = [[5000]+[5000+s]*15 for s in (200, -250, -250, 300, -100, -80, 250, -500, -250)]
        cal = [dict(topic=i, pools=pools) for i in range(63)]
        offers = t.offers(bank)
        fit = t.calibration(cal, offers, history)
        snapshot = copy.deepcopy(fit)
        rows = [dict(topic=i, reviews=[pools]*6) for i in (1, 2)]
        with patch.object(t.policy, "fit", side_effect=AssertionError):
            result = t.assess(rows, offers, fit)
        independent.check(history, bank, cal, rows, result)
        self.assertEqual(fit, snapshot)
        self.assertFalse(result["criteria"]["support"])
        self.assertEqual(len(result["contrasts"]), 10)
        self.assertEqual(sum(s["positive"] for s in result["support"]), 2*6*60)
        self.assertEqual(result["components"]["continue"][5]["tried"], 2*6*60*6)
        with self.assertRaises(ValueError):
            t.calibration(cal[:-1], offers, history)

    def test_direction_remains_after_intercept_removal(self):
        candidate = dict(seed=[100, 800], direction=[4, 5], window=3, regions=[[0, 10, -5, 0, 200, -7]])
        base = t.policy.rule(candidate, 0, common=True)
        step = t.policy.rule(candidate, 1, common=True)
        self.assertEqual((base["carry"], base["cut"], base["regions"][0][-1]), (50, 0, 0))
        self.assertEqual((step["carry"], step["cut"], step["regions"][0][-1]), (54, 5, -7))
