"""Known-answer and corruption checks for the independent result reader."""

import unittest
from copy import deepcopy

import external_recount as r


class TestAudit(unittest.TestCase):
    def setUp(self):
        self.path = [
            [0, None, "install", 1, [0, 5]],
            [1, 0, "keep", 1, [0, -1, -5]],
            [1, 0, "restore", 0, [0, None, 1]],
            [0, None, "failed", 0, None],
        ]
        self.utilities = [82, 77, 74, 82, 82]

    def test_regret_in_both_threshold_buckets(self):
        # A missed opportunity has regret even when the incumbent was kept.
        cutoff = r.DEN // 200
        for action in r.ACTIONS:
            for gap in (0, 1, cutoff - 1, cutoff, cutoff + 1):
                with self.subTest(action=action, gap=gap):
                    options = {k: cutoff * 2 for k in r.ACTIONS}
                    options[action] -= gap
                    slot = r.summarize_slot(options, action, action)
                    self.assertEqual(slot["regret_" + action], gap)
                    self.assertEqual(slot["any_regret_" + action], gap)
                    self.assertEqual(slot["material_regret_" + action], gap if gap >= cutoff else 0)
                    for other in set(r.ACTIONS) - {action}:
                        self.assertEqual(slot["any_regret_" + other], 0)
                        self.assertEqual(slot["material_regret_" + other], 0)
                    penalty = 0 if action == "keep" else gap
                    self.assertEqual(slot["any_loss_" + action], penalty)
                    self.assertEqual(slot["material_loss_" + action], penalty if gap >= cutoff else 0)

    def test_previous_means_previous_install(self):
        seq, choices = r.trace(self.path, self.utilities)
        self.assertEqual(seq, [82, 77, 77, 82, 82])
        slots = [r.summarize_slot(*item) for item in choices]
        self.assertEqual(sum(row["gain"] for row in slots), 0)
        self.assertEqual(slots[0]["any_harm_install"], 1)
        self.assertEqual(slots[1]["any_missed_return"], 1)
        self.assertEqual(slots[2]["any_help_restore"], 1)
        self.assertEqual(slots[3]["forced_failed"], 1)
        self.assertNotIn("install", choices[2][0])
        self.assertEqual(slots[3]["opportunities"], 0)

    def test_wrong_history(self):
        for k, v in ((0, 2), (1, None), (2, "keep"), (3, 1), (4, [0, 0, 0])):
            modified = deepcopy(self.path)
            modified[2][k] = v
            with self.assertRaises(ValueError):
                r.trace(modified, self.utilities)

    def test_masked_restore(self):
        path = deepcopy(self.path)
        path[2][2:4] = ["keep", 1]
        path[3][:4] = [1, 0, "failed", 1]
        seq, choices = r.trace(path, self.utilities, True)
        self.assertEqual(seq[-1], 77)
        self.assertEqual(choices[2][0], {"keep": 77})
        with self.assertRaises(ValueError):
            r.trace(path, self.utilities, False)

    def test_wrong_but_better_than_keep(self):
        row = r.summarize_slot({"keep": 3, "install": 6, "restore": 10}, "install", "install")
        self.assertEqual(row["any_harm_install"], 0)
        self.assertEqual(row["any_error_install"], 1)
        self.assertEqual(row["any_help_install"], 1)
        self.assertEqual(row["gain"], 3)
        self.assertEqual(row["regret"], 4)

    def test_shared_misses(self):
        s = r.DEN // 200
        a = r.summarize_slot({"keep": 1, "install": s + 1, "restore": s + 1}, "keep", "keep")
        self.assertEqual(a["material_missed_both"], 1)
        self.assertEqual(a["material_errors"], 1)
        self.assertEqual(a["best_tie"], 1)
        b = r.summarize_slot({"keep": 1, "install": s}, "keep", "keep")
        self.assertEqual(b["any_errors"], 1)
        self.assertEqual(b["material_errors"], 0)

    def test_tied_values(self):
        x = r.summarize_slot({"keep": 21, "restore": 21}, "restore", "restore")
        self.assertEqual(x["regret"], 0)
        self.assertEqual(x["any_harm_restore"], 0)
        self.assertEqual(x["any_help_restore"], 0)

    def test_pairing(self):
        z = r.cross_terms(7, 4, 10, 12)
        self.assertEqual((z["update_twice"], z["choice_twice"], z["interaction"]), (11, -1, 5))
        v = r.changes({"P": [8, 7], "Y": [8, 6]}, [({"keep": 8, "restore": 7}, "restore", "restore")], 1)
        self.assertEqual((v["proposals"], v["distance"], v["net"]), (-2, 1, -1))

    def test_common_denom(self):
        item = {
            "primary": ["10"] * 24,
            "approval": ["23"] * 24,
            "selectors": {k: str(int(i % 2)) * 24 for i, k in enumerate(r.REF)},
        }
        obs = [[10**6] * 4, [0] * 4] + [[50] * 4 for _ in range(6)]
        direct, judged, refs = r.menu_cost(item, obs)
        self.assertEqual(refs["root"], 0)
        self.assertEqual(refs["audit"], r.DEN)
        self.assertEqual(r.values(["1" * 24], item["primary"], direct), [r.DEN])
        self.assertEqual(r.values(["1" * 24], item["approval"], judged), [r.DEN])
        with self.assertRaises(ValueError):
            r.values(["2" * 24], item["primary"], direct)

    def test_all_contrasts(self):
        methods = {k: [0, 1, 2, 3, 4] for k in ("Y", "L", "P", "H", "C", "R", "S", *r.NAMED)}
        history = {a: deepcopy(methods) for a in r.ARMS}
        history["absent"]["L"] = [0, 3, 0, 0, 1]
        diff = r.differences(history, dict.fromkeys(r.REF, 1))
        self.assertEqual(len(diff), 53)
        self.assertEqual(diff["learn/learning_change_absent"], 5)
        self.assertEqual(diff["learn/learning_final_absent"], 3)
        self.assertEqual(diff["step/approval_3"], 1)
        self.assertEqual(diff["judge/authority_no_return"], 0)
        self.assertEqual(diff["learn/selector_ridge"], 3)

    def test_digest_must_be_supplied(self):
        for args in ([], ["--save"], ["--verify", "000"], ["--x", "5" * 64]):
            with self.assertRaises(ValueError):
                r.main(args)
        with self.assertRaises(ValueError):
            r.read("../SAMPLE.md", "9" * 64)

    def test_total_check_independent(self):
        history = {a: {k: [0, 1, 2, 3, 4] for k in ("Y", "L", "P", "H", "C", "R", "S", *r.NAMED)} for a in r.ARMS}
        diff = r.differences(history, dict.fromkeys(r.REF, 1))
        stats = {k: {"total": 0, "denominator": r.SCALE} for k in diff}
        points = {(b, j): diff for b in r.BLOCKS for j in r.JOURNALS}
        stub = {
            "draws": 50000,
            "seed": 729053,
            "family": 57,
            "estimable": 53,
            "generations": 4,
            "journals": 232,
            "blocks": 8,
            "alpha": [1, 1140],
            "decision": {"handoff": None},
            "effects": stats,
        }
        with self.assertRaises(ValueError):
            r.verdict(points, stub, {})


if __name__ == "__main__":
    unittest.main()
