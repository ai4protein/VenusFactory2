"""Synthetic synchronized delivery tests. No receipt or panel files."""
from collections import Counter
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from scripts.evidence_lab import direct_delivery as delivery, direct_transfer as tr


def candidate(gate, judge):
    return dict(seed=[0, gate, 0, 100, 0, -100, 0], axis=[1, 0, 0, 0, 0, 0, 0], judge=judge)


def example(failures=()):
    # G1 refuses. G2 tries. G3 returns to refusal on a harmful trial. Among
    # G4 and G5 proposals, refusal is now harmful relative to continuing G2.
    offers = [candidate(0, [50, 50, 0]), candidate(-1, [25, 50, 0]),
              candidate(0, [-5, 40, -5]), candidate(0, [0, 50, 0]), candidate(0, [0, 50, 0])]
    histories, batches = {}, {}
    for c in range(1, 7):
        blocks = batches[c] = [Counter({(0, 0, y, y): 1152})
                               for y in (0, 1000, -1000, 1000, 1000) for _ in range(3)]
        for arm in tr.ARMS:
            path = histories[f"{c}-{arm}"] = []
            for g in range(1, 6):
                error = "timeout" if (c, g, arm) in failures else None
                start = 3*(g-1)
                event = tr.policy.advance(path, arm, None if error else offers[g-1], error,
                                          blocks[:start], blocks[start:start+3])
                path.append(dict(event, slot=f"g{g}-c{c}-{arm}"))
    return histories, batches, Counter({(0, 0, 1000, 1000): 3456})


def external(histories, calibration):
    fits = tr.fit(histories, calibration)
    # Tied initial signals. Each synthetic challenger then earns 1000 twice.
    rows = [dict(topic=i, reviews=[[[0]*16 for _ in range(9)] for _ in range(6)]) for i in range(1, 5)]
    for row in rows:
        for i, (_, b, *_) in enumerate(tr.pairs.paired(2011, row)):
            q, offset = divmod(i, 24)
            for j in (1, 2):
                row["reviews"][q][3*(offset//8)+j][b] = 1000
    plan = dict(prior=[[0]*16 for _ in range(16)])
    groups = [tr.pairs.episodes(2011, row, plan) for row in rows]
    return groups, tr.assess(2011, rows, plan, fits), fits


class SynchronizedDelivery(unittest.TestCase):
    def test_one_failure_suppresses_only_its_own_path_round_and_replays_later_offers(self):
        inputs = example({(1, 3, "state")})
        old = deepcopy(inputs)
        frozen = delivery.freeze(*inputs)
        self.assertEqual(inputs, old)
        self.assertEqual(json.loads(json.dumps(frozen, allow_nan=False)), frozen)
        self.assertEqual(frozen["counts"], dict(masked_path_generations=1, logical_failures=1,
                                               withheld_deliveries=3))
        self.assertEqual(frozen["masks"], [dict(path=1, generation=3, failures={"state": "timeout"},
                                              withheld=["learn", "reset", "fixed"])])
        for arm in tr.ARMS:
            name = "1-"+arm
            event = frozen["events"][name][2]
            self.assertEqual((event["action"], event["gains"]), ("failed", [0, 0, 0]))
            self.assertEqual(event["withheld"], arm != "state")
            self.assertEqual(frozen["masked"][name][3], frozen["masked"][name][1 if arm == "reset" else 2])
            self.assertEqual(frozen["masked"]["2-"+arm], frozen["unmasked"]["2-"+arm])
            self.assertEqual(frozen["masked"][name][:3], frozen["unmasked"][name][:3])
        later = frozen["events"]["1-learn"][3]
        self.assertFalse(later["masked"])
        self.assertEqual(later["gains"], [-1000]*3)
        self.assertEqual((later["original_action"], later["action"]), ("accept", "reject"))
        self.assertTrue(later["retained_changed"])
        self.assertEqual(frozen["masked"]["1-fixed"][3]["judge"], [0, 50, 0])

    def test_shared_failed_start_and_multiple_losses_preserve_logical_counts(self):
        failures = {(4, 1, arm) for arm in tr.ARMS} | {(4, 3, "learn"), (4, 3, "reset"), (5, 3, "fixed")}
        frozen = delivery.freeze(*example(failures))
        self.assertEqual(frozen["counts"], dict(masked_path_generations=3, logical_failures=7,
                                               withheld_deliveries=5))
        self.assertEqual(frozen["masks"][0]["withheld"], [])
        for arm in tr.ARMS:
            self.assertEqual(frozen["masked"]["4-"+arm][1], frozen["masked"]["4-"+arm][0])

    def test_no_failures_no_effect_and_every_primary_comparison(self):
        histories, batches, calibration = example()
        frozen = delivery.freeze(histories, batches, calibration)
        self.assertEqual(frozen["unmasked"], frozen["masked"])
        groups, original, fits = external(histories, calibration)
        result = delivery.assess(frozen, groups, original, fits)
        self.assertEqual(result["unmasked"], result["masked"])
        self.assertEqual(len(result["shift_pp"]["ranking"]), 10)
        self.assertEqual(len(result["shift_pp"]["supervisor"]), 5)
        self.assertTrue(all(v == 0 for row in result["shift_pp"].values() for v in row.values()))
        self.assertIn("common_learn", result["unmasked"]["ranking"]["means"])
        self.assertEqual((result["groups"], result["triples"], result["remainder"]), (4, 1, 1))

    def test_original_bank_used_once_and_unchanged_in_both_conditions(self):
        histories, batches, calibration = example({(1, 3, "state")})
        frozen = delivery.freeze(histories, batches, calibration)
        groups, original, fits = external(histories, calibration)
        saved = deepcopy((frozen, groups, original, fits))
        with (patch.object(tr, "_donors", wraps=tr._donors) as donors,
              patch.object(tr.policy, "fit", side_effect=AssertionError("No external fitting"))):
            result = delivery.assess(frozen, groups, original, fits)
            donors.assert_called_once_with(fits, groups)
        self.assertEqual(saved, (frozen, groups, original, fits))
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        self.assertEqual(result["offers_per_triple"], 80)
        for level in ("ranking", "supervisor"):
            for key, shift in result["shift_pp"][level].items():
                self.assertEqual(shift, result["masked"][level]["gain_pp"][key]-
                                 result["unmasked"][level]["gain_pp"][key])
        masked = result["masked"]["ranking"]
        self.assertEqual(masked["gain_pp"]["common_reset"],
                         masked["means"]["common_reset"][5]-masked["means"]["common_learn"][5])
        self.assertAlmostEqual(result["shift_pp"]["ranking"]["state"], 10/6)

    def test_full_reconciliation_and_pinned_donors(self):
        histories, batches, calibration = example({(1, 3, "state")})
        frozen = delivery.freeze(histories, batches, calibration)
        groups, original, fits = external(histories, calibration)
        for field in ("losses", "supervisor"):
            bad = deepcopy(original)
            bad[field]["fixed"]["5"][2][0] += 0.001
            with self.assertRaisesRegex(ValueError, "external loss"):
                delivery.assess(frozen, groups, bad, fits)
        changed = deepcopy(fits)
        changed["offers"]["1"][0]["action"] = "failed"
        with self.assertRaisesRegex(ValueError, "offer bank"):
            delivery.assess(frozen, groups, original, changed)
        # This slot would be suppressed. It still has to reconcile before masking.
        histories["1-learn"][2]["gains"] = [0, 0, 0]
        with self.assertRaisesRegex(ValueError, "decision mismatch"):
            delivery.freeze(histories, batches, calibration)


if __name__ == "__main__":
    unittest.main()
