"""Synthetic checks for switching the supervisor while holding proposals fixed."""
from collections import Counter
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from scripts.evidence_lab import direct_reselection as replay, direct_transfer as transfer


def program(gate, judge):
    return dict(seed=[0, gate, 0, 100, 0, -100, 0], axis=[1, 0, 0, 0, 0, 0, 0],
                judge=judge)


def block(signal, count=1152):
    sample = Counter({(0, 0, signal, signal): count})
    if count < 1152:
        sample[0, 0, 0, 0] += 1152-count
    return sample


def fixture():
    # G2 gains +40 then +1000. The initial supervisor demands +50.
    # G3 repeats that same absolute offer. G4 can pass on a tie only
    # under the new permissive judge or unconditional adoption.
    stop = program(0, [50, 50, 0])
    go = program(-1, [-50, 100, -100])
    replacement = program(0, [100, 50, 0])
    histories, batches = {}, {}
    for c in range(1, 7):
        blocks = batches[c] = ([block(0)]*3+[block(1000, 46), block(1000), block(-1000)]
                               +[block(1000)]*3+[block(0)]*3+[block(1000)]*3)
        proposals = [stop, go, go, replacement, None]
        if c == 6:
            proposals = [None, go, go, replacement, go]
        for arm in transfer.ARMS:
            path = histories[f"{c}-{arm}"] = []
            for g, offer in enumerate(proposals, 1):
                start = 3*(g-1)
                event = transfer.policy.advance(path, arm, offer, None if offer else "timeout",
                                                blocks[:start], blocks[start:start+3])
                path.append(dict(event, slot=f"g{g}-c{c}-learn"))
    return histories, batches, Counter({(0, 0, 1000, 1000): 3456})


class Reselection(unittest.TestCase):
    def test_absolute_offers_refit_own_parent_failure_and_source(self):
        data = fixture()
        saved = deepcopy(data)
        result = replay.refit(*data)
        self.assertEqual(data, saved)
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        paths = result["checkpoints"]
        inherit, fixed, initial, all_valid = (paths[k]["1"] for k in replay.METHODS)
        self.assertEqual([r["source"] for r in inherit], [0, 1, 1, 3, 4, 4])
        self.assertEqual([r["source"] for r in fixed], [0, 1, 2, 2, 2, 2])
        self.assertEqual([r["source"] for r in initial], [0, 1, 1, 3, 3, 3])
        self.assertEqual([r["source"] for r in all_valid], [0, 1, 2, 3, 4, 4])
        self.assertEqual(inherit[2]["gains"], [40, 1000, -1000])
        self.assertEqual(inherit[3]["gains"], [1000]*3)
        self.assertEqual(fixed[3]["gains"], [0]*3)
        self.assertEqual(inherit[4]["judge"], [-50, 100, -100])
        self.assertEqual(initial[4]["judge"], [50, 50, 0])
        self.assertEqual(fixed[4]["judge"], [0, 50, 0])
        self.assertIsNone(all_valid[4]["judge"])
        for method in replay.METHODS:
            path = paths[method]["1"]
            self.assertEqual(path[5]["action"], "failed")
            self.assertEqual(path[5]["gains"], [0, 0, 0])
            self.assertEqual(path[5]["retained"], path[4]["retained"])
            self.assertEqual(paths[method]["6"][1]["source"], 0)
            self.assertEqual(paths[method]["6"][1]["action"], "failed")
        self.assertEqual(paths["initial"]["6"][2]["judge"], [0, 50, 0])

    def test_refit_uses_reserved_calibration_only_after_selection(self):
        histories, batches, calibration = fixture()
        for c in range(1, 7):
            path = histories[f"{c}-learn"] = []
            proposal = dict(program(0, [0, 50, 0]), axis=[0, 100, 0, 0, 0, 0, 0])
            for g in range(5):
                event = transfer.policy.advance(path, "learn", proposal, None,
                                                batches[c][:3*g], batches[c][3*g:3*g+3])
                path.append(event)
        fit = replay.refit(histories, batches, calibration)["checkpoints"]
        other = replay.refit(histories, batches, Counter({(0, 0, -1000, -1000): 3456}))["checkpoints"]
        for method in replay.METHODS:
            for c in replay.CHAINS:
                for a, b in zip(fit[method][c][1:], other[method][c][1:], strict=True):
                    self.assertEqual((a["step"], b["step"]), (-1, 0))
                    self.assertNotEqual(a["rule"], b["rule"])
                    for key in ("action", "judge", "source", "gains", "retained"):
                        self.assertEqual(a[key], b[key])

    def test_external_agreement_with_original_assessment_no_refitting(self):
        histories, batches, calibration = fixture()
        fitted = replay.refit(histories, batches, calibration)
        plan = dict(prior=[[0]*16 for _ in range(16)])
        # All initial signals are tied. Ranking pairs differ in later pools.
        rows = [dict(topic=i, reviews=[[[0]*16, [0, 1000]*8, [0, 1000]*8]*3]*6)
                for i in range(1, 5)]
        original = transfer.assess(2010, rows, plan, transfer.fit(histories, calibration))
        groups = [transfer.pairs.episodes(2010, row, plan) for row in rows]
        with patch.object(replay.policy, "fit", side_effect=AssertionError("Test-set calibration")):
            result = replay.assess(fitted, groups, original)
        self.assertEqual(result["losses"]["inherit"], original["losses"]["learn"])
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        for method in replay.METHODS:
            self.assertEqual(len(result["means"][method]), 6)
            self.assertEqual(len(result["losses"][method]["6"][5]), 4)
        # Even a nonterminal, nonfirst observation has to agree exactly.
        original["losses"]["learn"]["5"][2][3] += 0.00001
        with self.assertRaisesRegex(ValueError, "external retrieval"):
            replay.assess(fitted, groups, original)

    def test_final_actions_and_decisions_are_separate_and_sign_is_paired(self):
        frozen = replay.refit(*fixture())
        groups = [Counter({(0, 0, 1000, 1000): 144}), Counter({(0, 0, 0, 0): 144})]
        # Inherit selects the refusal rule on paths 1-5. It accepts on path 6.
        reference = {str(c): [[10.0, 0.0] if row["rule"][1] == 0 else [0.0, 0.0]
                              for row in frozen["checkpoints"]["inherit"][str(c)]] for c in range(1, 7)}
        result = replay.assess(frozen, groups, dict(losses=dict(learn=reference)))
        fixed, unconditional = (result["differences"][m] for m in ("fixed", "all"))
        self.assertEqual(fixed["changed"], 5*2*144)
        self.assertEqual(fixed["trial_changed"], fixed["changed"])
        self.assertEqual(fixed["opportunities"], 6*2*144)
        self.assertEqual(fixed["gain_pp"], -25/6)
        self.assertEqual(fixed["by_path"]["1"]["different_generations"], [2, 3, 4])
        self.assertEqual(fixed["by_path"]["1"]["gain_pp"], -5)
        self.assertGreater(unconditional["decisions_changed"], 0)
        self.assertEqual(unconditional["rule_changed"], 0)
        self.assertEqual(unconditional["changed"], 0)
        self.assertEqual(unconditional["gain_pp"], 0)

    def test_reject_incomplete_or_corrupted_paths_and_opportunities(self):
        histories, batches, calibration = fixture()
        clean = replay.refit(histories, batches, calibration)
        for k, bad in (("cells", []), ("incumbent", {}), ("retained", {}), ("action", "reject"),
                       ("gains", [0, 0, 0]), ("deltas", []), ("before", {}), ("slot", "g1-c1-learn")):
            changed = deepcopy(histories)
            changed["1-learn"][2][k] = bad
            with self.subTest(k=k), self.assertRaises(ValueError):
                replay.refit(changed, batches, calibration)
        with self.assertRaises(ValueError):
            replay.refit(histories, batches, Counter())
        with self.assertRaises(ValueError):
            replay.assess(clean, [Counter()], {})
        histories["1-learn"][4]["proposed"] = program(0, [0, 50, 0])
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            replay.refit(histories, batches, calibration)


if __name__ == "__main__":
    unittest.main()
