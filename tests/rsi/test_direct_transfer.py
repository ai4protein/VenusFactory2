"""Closed-form synthetic rankings and histories. No source panels or receipts."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from unittest import TestCase
from unittest.mock import patch

from scripts.evidence_lab import direct_transfer as transfer


YEAR = 2091
PLAN = {"prior": [[0]*16 for _ in range(16)]}
CAL = Counter({(0, 0, 1000, 1000): 24*144})
BASE = dict(seed=[0, 0, 0, 50, 0, 0, 0], axis=[1, 0, 0, 0, 0, 0, 0], judge=[0, 0, 0])
SWITCH = dict(BASE, seed=[0, -3000, 0, 50, 0, -3000, 0])


def histories(changes=None):
    changes = changes or {}
    records = {}
    for c in range(1, 7):
        for arm in ("learn", "fixed", "state", "reset"):
            path = []
            for g in range(1, 6):
                parent = transfer.policy.INITIAL if g == 1 else path[0 if arm == "reset" else -1]["retained"]
                action, proposal = changes.get((c, arm, g), ("initialize", BASE) if g == 1
                                               else ("reject", parent))
                retained = proposal if action in ("accept", "initialize") else parent
                if arm == "fixed":
                    retained = dict(retained, judge=[0, 50, 0])
                path.append(dict(before=parent, proposed=proposal, retained=retained, action=action,
                                 error="delivery" if proposal is None else None))
            records[f"{c}-{arm}"] = deepcopy(path)
    return records


def document(topic, x, y, z):
    # Give each directed pair exactly the specified three differences.
    reviews = [[[5000]*16 for _ in range(9)] for _ in range(6)]
    for q in range(6):
        for start in (0, 3, 6):
            prefix = f"vf-direct-pairs-v1|{YEAR}|{topic}|{q}|{start}|"
            order = sorted(range(16), key=lambda r: sha256((prefix+str(r)).encode()).digest())
            for challenger in order[1::2]:
                for j, delta in enumerate((x, y, z)):
                    reviews[q][start+j][challenger] += delta
    return dict(topic=topic, reviews=reviews)


def rows():
    return [document(i, *triple) for i, triple in enumerate((
        (0, 1000, 1000), (0, -500, -500), (0, -1000, -1000),
        (0, 1000, 1000), (0, -500, -500), (0, 1000, 1000),
        (100, 100, 200), (100, -300, -600)), 1)]


def single_donor():
    return transfer.fit(histories({(1, "learn", 2): ("rollback", SWITCH),
                                   (1, "learn", 3): ("failed", None)}), CAL)


class DirectTransferTests(TestCase):
    def test_checkpoint_refits_reset_parent_and_neutral_start(self):
        drift = dict(SWITCH, axis=[0, -1, 0, 0, 0, -1, 0])
        history = histories({(3, "reset", 2): ("accept", SWITCH),
                             (2, "state", 3): ("accept", drift),
                             (4, "learn", 5): ("accept", SWITCH)})
        before = deepcopy(history)
        result = transfer.fit(history, CAL)
        self.assertEqual(history, before)
        self.assertEqual(result, json.loads(json.dumps(result)))
        checks = result["checkpoints"]
        self.assertEqual(len(checks), 6*8)
        self.assertTrue(all(len(v) == 6 for v in checks.values()))
        self.assertEqual(checks["3-reset"][2]["rule"], SWITCH["seed"])
        self.assertEqual(checks["3-reset"][3]["rule"], BASE["seed"])
        self.assertEqual(checks["4-common_learn"][5]["rule"], BASE["seed"])
        self.assertEqual(checks["2-state"][3]["step"], 0)
        self.assertEqual(checks["2-common_state"][3]["step"], 1)
        self.assertEqual(checks["2-common_state"][3]["scores"], [6912000, 6912000, 0, 6912000, 0])
        self.assertEqual(checks["1-fixed"][1]["judge"], [0, 50, 0])
        self.assertEqual(checks["1-learn"][1]["judge"], [0, 0, 0])
        self.assertEqual(sum(map(len, result["offers"].values())), 96)

    def test_one_rolled_back_donor_and_one_failure(self):
        fitted = single_donor()
        offers = fitted["offers"]["1"]
        failed = next(r for r in offers if r["action"] == "failed")
        self.assertEqual(failed["challenger"], failed["parent"])
        self.assertEqual(fitted["checkpoints"]["1-learn"][2]["rule"], BASE["seed"])
        before = deepcopy(fitted)
        with patch.object(transfer.policy, "fit", side_effect=AssertionError("test refit")), \
             patch.object(transfer.controls, "fit", side_effect=AssertionError("test refit")):
            result = transfer.assess(YEAR, rows(), PLAN, fitted)
        self.assertEqual(before, fitted)
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        support = result["support"]
        self.assertEqual((support["groups"], support["triples"], support["remainder"]), (8, 2, 2))
        self.assertEqual((support["positive"], support["negative"]), (1, 1))
        self.assertEqual((support["supervisor_positive"], support["supervisor_negative"]), (1, 1))
        self.assertEqual(support["by_path"]["1"]["supervisor_negative"], 0)
        self.assertEqual(support["by_path"]["2"]["supervisor_negative"], 1)
        self.assertEqual(support["per_triple"][0]["refused"], 95)
        self.assertEqual(support["by_path"]["1"]["per_triple"][0]["refused"], 80)
        self.assertEqual(support["by_path"]["2"]["per_triple"][0]["refused"], 79)
        # A=1000, B=-500, C=-1000 then +1000. G0 continues, G1 withdraws.
        outer = result["supervisor"]
        self.assertEqual(outer["learn"]["1"], [[0.0, 0.0]]*6)
        for c in map(str, range(2, 7)):
            self.assertEqual(outer["learn"][c][0], [1500/16000, 500/16000])
            self.assertEqual(outer["learn"][c][1], [500/16000, 1500/16000])
            self.assertEqual(outer["fixed"][c][5], outer["learn"][c][0])
            self.assertEqual(outer["none"][c][5], [0, 1000/16000])
            self.assertEqual(outer["all"][c][5], outer["learn"][c][0])
        comp = result["components"]["supervisor"]["learn"][5]
        self.assertEqual((comp["tried"], comp["continued"], comp["withdrawn"]), (10, 0, 10))
        self.assertEqual(comp["false_rollback"], 5000)
        self.assertEqual(comp["avoided"], 5000)
        self.assertEqual(comp["trial_harm"], 5000)
        self.assertEqual(result["components"]["supervisor"]["learn"][0]["false_accept"], 5000)
        change = result["discordance"]["supervisor"]["g0"]
        self.assertEqual((change["saved"], change["lost"]), (5000, 5000))
        self.assertEqual(change["review_changed_same_trial"], 10)
        self.assertEqual(result["upper"]["supervisor"]["floor"], 5000)

    def test_fixed_controls_components_and_forced_continuation(self):
        fitted = transfer.fit(histories({(2, "learn", 4): ("accept", SWITCH)}), CAL)
        result = transfer.assess(YEAR, rows(), PLAN, fitted)
        losses = result["losses"]
        self.assertEqual(set(losses), set(transfer.METHODS))
        for curve in losses.values():
            self.assertEqual(set(curve), set(map(str, range(1, 7))))
            for checkpoints in curve.values():
                self.assertEqual(len(checkpoints), 6)
                self.assertTrue(all(len(block) == 8 for block in checkpoints))
        for name in transfer.controls.NAMES:
            self.assertEqual(losses[name]["6"], [losses[name]["1"][0]]*6)
        self.assertEqual(losses["learn"]["2"][0], losses["strict"]["2"][0])
        self.assertEqual(losses["learn"]["2"][4], losses["all"]["2"][4])
        self.assertEqual(losses["common_learn"]["2"][4], losses["strict"]["2"][4])
        self.assertEqual(losses["strict"]["6"][5], [10, 0, 0, 10, 0, 10, 0, 1.5])
        self.assertEqual(losses["continue"]["6"][5][-1], 4.5)
        self.assertEqual(losses["nonstrict"]["6"][5][0], 0)
        self.assertEqual(losses["prior_only"]["6"][5], losses["none"]["6"][5])
        parts = result["components"]["ranking"]
        for g in range(6):
            self.assertEqual(parts["continue"][g]["tried"], parts["learn"][g]["tried"])
            self.assertEqual(parts["continue"][g]["withdrawn"], 0)
        total = 8*6*144
        for name, curve in losses.items():
            for g in range(6):
                pp = sum(sum(path[g]) for path in curve.values())/(8*6)
                self.assertEqual(parts[name][g]["opportunities"], total)
                self.assertAlmostEqual(parts[name][g]["cost"]/(200*total), pp)
                self.assertAlmostEqual(sum(parts[name][g]["loss_pp"].values()), pp)
                self.assertGreaterEqual(result["upper"]["ranking"]["available_pp"][name][g], 0)

    def test_round_once_at_half_even_and_no_reversed_offers(self):
        groups = [Counter({(0, 0, v, 0): 1, (0, 0, 0, 0): 143}) for v in (144, 432, -432)]
        union, banks = transfer._donors(single_donor(), groups)
        self.assertEqual(union[0], Counter({(0, 0, 0, 0): 95, (0, 0, 2, -2): 1}))
        self.assertEqual(banks[1][0], Counter({(0, 0, 0, 0): 80}))
        self.assertEqual(banks[2][0], Counter({(0, 0, 0, 0): 79, (0, 0, 2, -2): 1}))

    def test_nonzero_prior_orientation_and_two_different_scales(self):
        # A 50:50 review multiplies the combined score by 50, not 100.
        same_as_prior4 = dict(BASE, seed=[400, 0, 0, 50, 200, 0, 0])
        fitted = transfer.fit(histories({(2, "state", 4): ("accept", same_as_prior4)}), CAL)
        plan = {"prior": [[(j-i)*125 for j in range(16)] for i in range(16)]}
        panel = rows()
        result = transfer.assess(YEAR, panel, plan, fitted)
        expected = []
        for doc in panel:
            cost = 0
            for q, pools in enumerate(doc["reviews"]):
                for start in (0, 3, 6):
                    prefix = f"vf-direct-pairs-v1|{YEAR}|{doc['topic']}|{q}|{start}|"
                    order = sorted(range(16), key=lambda i: sha256((prefix+str(i)).encode()).digest())
                    for a, b in zip(order[::2], order[1::2]):
                        x, y, z = [p[b]-p[a] for p in pools[start:start+3]]
                        margin = x+(b-a)*500
                        cost += max(y, 0)+max(z, 0)
                        if margin > 0:
                            cost -= y
                            if margin+y > 0:
                                cost -= z
            expected.append(cost/(144*200))
        losses = result["losses"]
        self.assertEqual(losses["state"]["2"][4], expected)
        self.assertEqual(losses["prior4"]["3"][1], expected)
        self.assertNotEqual(losses["strict"]["2"][4], expected)
        self.assertEqual(losses["common_state"]["2"][4], losses["strict"]["2"][4])
        floor = result["upper"]["ranking"]
        self.assertLessEqual(floor["floor"], floor["without_prior"])
        self.assertLessEqual(floor["future"], floor["floor"])

    def test_missing_slots_malformed_groups_and_incomplete_triples(self):
        fitted = single_donor()
        group = rows()[:2]
        tiny = transfer.assess(YEAR, group, PLAN, fitted)
        self.assertEqual(tiny["support"]["remainder"], 2)
        self.assertEqual(tiny["supervisor"]["learn"]["1"], [[]]*6)
        self.assertIsNone(tiny["upper"]["supervisor"]["floor_pp"])
        with self.assertRaises(ValueError):
            transfer.assess(YEAR, group[::-1], PLAN, fitted)
        group[1]["reviews"].pop()
        with self.assertRaises(ValueError):
            transfer.assess(YEAR, group, PLAN, fitted)
        fitted["offers"]["1"][0] = fitted["offers"]["1"][1]
        with self.assertRaises(ValueError):
            transfer.assess(YEAR, rows(), PLAN, fitted)
        fitted = single_donor()
        failed = next(o for o in fitted["offers"]["1"] if o["action"] == "failed")
        failed["challenger"]["rule"][0] = 900
        with self.assertRaises(ValueError):
            transfer.assess(YEAR, rows(), PLAN, fitted)
        paths = histories()
        del paths["6-state"]
        with self.assertRaises(ValueError):
            transfer.fit(paths, CAL)
        short = histories()
        short["3-fixed"].pop()
        with self.assertRaises(ValueError):
            transfer.fit(short, CAL)
        with self.assertRaises(ValueError):
            transfer.fit(histories(), Counter({(0, 0, 0, 0): 24*144-1}))
