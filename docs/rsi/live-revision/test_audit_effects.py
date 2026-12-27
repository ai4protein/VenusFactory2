"""Behavioral tests using only synthetic batches and invented writing histories."""
from copy import deepcopy
from fractions import Fraction as Q
from random import Random
import unittest

import audit_effects
import lag_estimates
import lag_score
import lag_transfer


def _fixture():
    rng = Random(784)
    panels = []
    for j in range(3):
        windows = []
        for t in range(20):
            rows = tuple((tuple(rng.randrange(1_000_001) for _ in range(7)), rng.randrange(2))
                         for _ in range(2 + j + t % 3))
            windows.append(lag_score.aggregate(rows))
        panels.append(dict(windows=windows))
    bank = dict(panels=panels)
    rules = [dict(entry="u", keep="last"), dict(entry=1, keep=0),
             dict(entry=["add", "under", "u"], keep=["sub", "u", "over"])]
    pilot = dict(stopped=False, paths={})
    for i, arm in enumerate(("linked", "masked", "reassigned")):
        for s in range(3):
            chain = [dict(installed=rules[(i+s+g//2) % 3]) for g in range(5)]
            if s == 0:
                chain[-1] = chain[0]
            pilot["paths"][f"{s}-{arm}"] = dict(path=chain)
    transfer = lag_transfer.rollout(bank, pilot)
    return bank, pilot, transfer, lag_estimates.summarize(transfer)


class Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bank, cls.pilot, cls.transfer, cls.summary = _fixture()

    def test_two_levels_of_verification(self):
        self.assertTrue(audit_effects.verify(self.transfer, self.summary))
        self.assertTrue(audit_effects.verify(self.transfer, self.summary, self.bank, self.pilot))
        self.assertEqual(self.summary["scored"], sum(2+j+i%3 for j in range(3)
                                                    for i in (6, 7, 10, 11, 14, 15, 18, 19)))
        self.assertNotEqual(self.summary["estimates"]["value"],
                            self.summary["estimates"]["weighted"])

    def test_one_panel_is_descriptive(self):
        single = deepcopy(self.transfer)
        single["panels"] = single["panels"][:1]
        stats = lag_estimates.summarize(single)
        self.assertFalse(stats["deletion"]["robust"])
        self.assertFalse(stats["encouraging"])
        self.assertTrue(audit_effects.verify(single, stats))

    def test_deletion_and_support_tampering(self):
        for axis in ("panels", "sequences"):
            bad = deepcopy(self.summary)
            minima = bad["deletion"]["minimum"][axis]
            minima["1-3-full"] = str(Q(minima["1-3-full"])+1)
            with self.assertRaisesRegex(ValueError, "deletion"):
                audit_effects.verify(self.transfer, bad)
        bad = deepcopy(self.summary)
        bad["support"]["5-executed"]["errors"]["missed"] += 1
        with self.assertRaisesRegex(ValueError, "support"):
            audit_effects.verify(self.transfer, bad)

    def test_resummarizing_does_not_hide_a_wrong_denominator(self):
        bad = deepcopy(self.transfer)
        bad["panels"][0]["denominator"] += 1
        with self.assertRaisesRegex(ValueError, "record denominator"):
            audit_effects.verify(bad, lag_estimates.summarize(bad), self.bank, self.pilot)

    def test_wrong_joint_loss_even_when_mean_unchanged(self):
        bad = deepcopy(self.transfer)
        row = bad["panels"][0]["gates"]["accept"]
        row["windows"][:2] = reversed(row["windows"][:2])
        with self.assertRaisesRegex(ValueError, "joint loss"):
            audit_effects.verify(bad, lag_estimates.summarize(bad), self.bank, self.pilot)

    def test_wrong_legal_action_ceiling(self):
        bad = deepcopy(self.transfer)
        row = bad["panels"][0]
        row["by_wave"][0] = str(Q(row["by_wave"][0])+4)
        row["ceiling"] = str(Q(row["ceiling"])+1)
        with self.assertRaisesRegex(ValueError, "legal-action"):
            audit_effects.verify(bad, lag_estimates.summarize(bad), self.bank, self.pilot)

    def test_replayed_history_matters_even_for_forced_refusal(self):
        for mode in ("full", "executed", "cold", "reassigned"):
            bad = deepcopy(self.transfer)
            key = bad["paths"]["0-linked"][1]
            loss = bad["panels"][0]["rules"][key]["results"][mode]["losses"]
            i = loss["actions"].index("R")
            forced = list(loss["forced"])
            forced[i] = "0" if forced[i] == "1" else "1"
            loss["forced"] = "".join(forced)
            with self.assertRaisesRegex(ValueError, "history"):
                audit_effects.verify(bad, lag_estimates.summarize(bad), self.bank, self.pilot)

    def test_wrong_stage_allocation(self):
        bad = deepcopy(self.transfer)
        key = bad["paths"]["1-linked"][5]
        contrast = bad["panels"][0]["rules"][key]["comparisons"]["executed"]
        contrast["entry"]["total"] = str(Q(contrast["entry"]["total"])+1)
        contrast["keep"]["total"] = str(Q(contrast["keep"]["total"])-1)
        with self.assertRaisesRegex(ValueError, "stage effect"):
            audit_effects.verify(bad, lag_estimates.summarize(bad), self.bank, self.pilot)

    def test_swapped_checkpoints(self):
        bad = deepcopy(self.transfer)
        chain = bad["paths"]["0-linked"]
        chain[1], chain[3] = chain[3], chain[1]
        with self.assertRaisesRegex(ValueError, "checkpoint"):
            audit_effects.verify(bad, lag_estimates.summarize(bad), self.bank, self.pilot)


if __name__ == "__main__":
    unittest.main()
