import json
from copy import deepcopy
from fractions import Fraction
from math import fsum
from unittest import TestCase

from scripts.evidence_lab import operator_supervision as review


def histories(mask=0):
    return {p: [dict(slot=f"g{g}-p{p}", retained={
        k: [mask, 100, 1000, 1, 0, 0] for k in review.ACTIONS
    }) for g in range(1, 6)] for p in review.PATHS}


def data(n=202):
    return {arm: {str(i): [800000]*n for i in range(1, 61)}
            for arm in ("paired", "mixed", "pooled", "parent", "empirical")}


def put(losses, i, start, rows):
    for arm, case in zip(("paired", "mixed", "pooled"), rows, strict=True):
        losses[arm][str(i)][start:start+3] = [800000 - 1000*v for v in case]


def example():
    losses = data()
    for i in range(1, 25):
        for j in range(20, 50, 3):
            put(losses, i, j, [(-1, 2, 0), (1, 0, -1), (1, -1, 1)])
    put(losses, 25, 50, [(-1, 2, -1), (1, 0, -1), (1, -1, 1)])
    put(losses, 37, 50, [(-1, -1, 1), (1, 0, 1), (1, -1, -1)])
    return losses


class SupervisionTest(TestCase):
    def test_costs_and_action_accounting(self):
        losses, paths = example(), histories()
        snapshot = deepcopy((losses, paths))
        levels, counts, choices = review.run(paths, losses)
        self.assertEqual(snapshot, (losses, paths))
        self.assertEqual(set(levels), {"aligned", "shuffled", "reject", "accept",
                         "rollback", "empty", "empirical", "prior20", "all", "none"})
        self.assertEqual(choices["aligned"]["1"][0][0], "RAWRAWRRR")
        self.assertEqual(choices["aligned"]["1"][1][0], "AWAWWAWWW")
        self.assertEqual(choices["aligned"]["2"][1][0], "W"*9)
        self.assertEqual(choices["empirical"]["1"][0][0], "AWAWWAWWW")
        self.assertEqual(choices["all"]["1"][0][0], "A"*9)
        self.assertEqual(choices["none"]["1"][0][0], "R"*9)
        self.assertEqual(levels["empty"]["1"][0][0], 5*6.25/1800)
        baseline, current = counts["aligned"][:2]
        self.assertEqual(baseline["regret_bp"], 5*6.25)
        self.assertEqual(current["regret_bp"], 5*6.25)
        self.assertEqual(baseline["actual"]["rollback"]["positive_regret"], 2)
        self.assertEqual(baseline["actual"]["rollback"]["c_error"], 1)
        for k in review.ACTIONS:
            self.assertEqual(baseline["actual"][k]["c_error"], 1)
            row = current["original"][k]
            self.assertEqual((row["improved"], row["harmed"], row["net_bp"]), (1, 1, 0))
            self.assertEqual(row["tied"], 5400-6 if k == "reject" else 0)
        for name in levels:
            for g, record in enumerate(counts[name]):
                curve = [v for p in review.PATHS for v in levels[name][p][g]]
                self.assertEqual(len(curve), 12*50)
                self.assertEqual(record["offers"], 12*50*9)
                self.assertAlmostEqual(fsum(curve)/len(curve), record["mean_regret_pp"])
                self.assertEqual(sum(v["regret_bp"] for v in record["actual"].values()),
                                 record["regret_bp"])
                self.assertEqual(sum(v["net_bp"] for v in record["original"].values()),
                                 baseline["regret_bp"]-record["regret_bp"])
                for v in record["original"].values():
                    self.assertEqual(v["changed"], v["improved"]+v["harmed"]+v["tied"])
        json.dumps((levels, counts, choices), allow_nan=False)

    def test_columns_packet_order_and_prior_rounding(self):
        losses = example()
        for arm, delta in zip(review.ARMS, (80, 240, -240), strict=True):
            losses[arm]["25"][:20] = [800000-delta]*20
        losses["paired"]["60"][199] = 799999
        sample, groups = review._cases(losses)
        self.assertEqual(len(sample), 720)
        self.assertEqual(sample[0:30:10], [(0, -6.25, 12.5, 0), (0, 6.25, 0, -6.25),
                                            (0, 6.25, -6.25, 6.25)])
        self.assertEqual([r[0] for r in groups["1"][0]], [0, 2, -2]+[0]*6)
        self.assertEqual(groups["12"][-1][6][-1], Fraction(1, 160))
        # Neither unassigned packet columns nor the incomplete final triple enter.
        losses["mixed"]["1"][50:] = [1000]*152
        losses["paired"]["25"][20:50] = [0]*30
        losses["pooled"]["60"][-2:] = [0, 0]
        self.assertEqual(review._cases(losses), (sample, groups))

    def test_separate_action_permutations_and_retained_states(self):
        losses = data(200)
        for i in range(1, 61):
            direction = 1 if i % 2 else -1
            for arm in review.ARMS:
                losses[arm][str(i)][:20] = [800000-1000*direction]*20
            for j in range(20, 50, 3):
                put(losses, i, j, [(-1, direction, 0), (1, 0, -direction),
                                   (1, -1, direction)])
            put(losses, i, 50, [(-1, 1, 0), (1, 0, -1), (1, -1, 1)])
        paths = histories(mask=1)
        paths["1"][1]["retained"] = review.policy.INITIAL
        _, _, choices = review.run(paths, losses)
        self.assertEqual(choices["aligned"]["1"][1][0], "WWA"*3)
        self.assertEqual(choices["aligned"]["2"][1][0], "RAW"*3)
        self.assertEqual(choices["aligned"]["1"][2][0], "RAW"*3)
        self.assertEqual(choices["prior20"]["1"][0][0], "A"*9)
        self.assertEqual(choices["prior20"]["2"][0][0], "R"*9)
        self.assertNotEqual(choices["aligned"], choices["shuffled"])
        for p in review.PATHS:
            for index, action in enumerate(("reject", "accept", "rollback")):
                for j in range(9):
                    source = "shuffled" if j % 3 == index else "aligned"
                    self.assertEqual(choices[action][p][1][0][j], choices[source][p][1][0][j])
        # Consequences of a test case may change costs but cannot affect decisions.
        losses["paired"]["25"][52] = 0
        losses["mixed"]["25"][52] = 0
        self.assertEqual(review.run(paths, losses)[2], choices)

    def test_reject_malformed_inputs(self):
        for mutation in (
            lambda d: d.pop("empirical"),
            lambda d: d["paired"].pop("60"),
            lambda d: d["mixed"]["1"].pop(),
            lambda d: d["mixed"]["1"].__setitem__(0, True),
            lambda d: d["pooled"]["60"].__setitem__(-1, 5.0),
            lambda d: d["parent"]["13"].__setitem__(1, 0),
            lambda d: d["empirical"]["2"].__setitem__(2, 0),
            lambda d: d["pooled"]["1"].__setitem__(0, 1600001),
            lambda d: d["pooled"]["1"].__setitem__(0, -1),
        ):
            rows = data()
            mutation(rows)
            with self.assertRaises(ValueError):
                review.run(histories(), rows)
        with self.assertRaises(ValueError):
            review.run(histories(), data(199))
        for mutation in (lambda d: d.pop("12"), lambda d: d["2"].pop(),
                         lambda d: d["1"][1].update(slot="g1-p1"),
                         lambda d: d["1"][1]["retained"]["reject"].__setitem__(0, 16)):
            paths = histories()
            mutation(paths)
            with self.assertRaises(ValueError):
                review.run(paths, data())
