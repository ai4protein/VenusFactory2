"""Constructed counterexamples for fixed-seed and initial-axis comparisons."""
from copy import deepcopy
import json
import unittest

from scripts.evidence_lab import inheritance_axes as axes


START = dict(gate=0, carry=50, cuts=[0]*9)
ALL = dict(gate=-10001, carry=50, cuts=[-10001]*9)
GATE = dict(seed=START, axis=[1000, 0]+[0]*9, window=4)
CARRY = dict(seed=START, axis=[0, 10]+[0]*9, window=1)
RAW = dict(CARRY, seed=ALL)


def group(i, values=(-1000, 2000, 2000)):
    return dict(topic=i, reviews=[[[5000]+[5000+x]*15 for x in values*3] for _ in range(6)])


def inputs(*, negative=False):
    histories, donors = {}, {}
    for c in range(1, 7):
        # First proposal is declined. Active acquires a carry axis, then
        # changes both the axis and the seed. Frozen keeps its initial axis.
        for arm, retained in {
            "active": [None, CARRY, CARRY, dict(GATE, seed=ALL), dict(GATE, seed=ALL)],
            "frozen": [None, GATE, GATE, GATE, GATE],
            "state": [None]*5,
            "empirical": [None]*5,
        }.items():
            path = [dict(retained=p, generator=p, after=START, error=None) for p in retained]
            if arm != "empirical":
                path[0].update(generator=RAW)
            histories[f"{c}-{arm}"] = path
        for arm in ("record", "shuffled", "state", "empirical"):
            donors[f"{c}-{arm}"] = [
                dict(before=START, proposal=START, error=None, after=START,
                     slot=None if arm == "empirical" else f"g{i}-c{c}-"+("shared" if i == 1 else arm))
                for i in range(1, 6)]
    rows = [group(i) for i in range(1, 61)]
    if negative:
        rows[1] = group(2, (-1000, -1000, -1000))
    return histories, rows, axes.transfer.analyse(histories, donors, rows)


class AxisDiagnostics(unittest.TestCase):
    def test_separate_initial_access_axis_improvement_and_seed(self):
        h, rows, tables = inputs()
        original = deepcopy((h, rows, tables))
        out = axes.analyse(h, rows, tables)
        self.assertEqual(original, (h, rows, tables))
        self.assertEqual(json.loads(json.dumps(out, allow_nan=False)), out)
        self.assertEqual(out["panel"]["pairs"], 30)
        active = out["arms"]["active"]
        # The raw G1 generator earns a gain from its seed alone. Its carry
        # direction cannot improve START on this panel. Gate step -2 can.
        self.assertEqual(active["raw_axis"], [10]*6)
        self.assertAlmostEqual(active["raw_generator"][0], 10/3)
        self.assertEqual(active["carry"], [10]*6)
        self.assertAlmostEqual(active["gate"][-1], 10/3)
        self.assertEqual(active["first"], [10]*6)
        self.assertEqual(active["axis"][:4], [10]*4)
        self.assertAlmostEqual(active["axis"][-1], 10/3)
        self.assertEqual(active["adaptation"], [0]*6)
        self.assertAlmostEqual(active["refinement_gain"][-1], 20/3)
        self.assertAlmostEqual(out["arms"]["frozen"]["acquisition_gain"][-1], 20/3)
        self.assertEqual(out["arms"]["frozen"]["refinement_gain"], [0]*6)
        status = out["availability"]["active"]
        self.assertEqual([row["first_acquired"] for row in status], [0, 0, 6, 0, 0, 0])
        self.assertEqual([row["changed_axis"] for row in status], [0, 0, 0, 0, 6, 0])
        self.assertEqual([row["differs_from_first"] for row in status], [0, 0, 0, 0, 6, 6])
        self.assertEqual(out["availability"]["state"][5]["missing"], 6)
        self.assertEqual(out["arms"]["state"]["axis_gain"], [0]*6)
        for terms in out["decomposition"].values():
            self.assertAlmostEqual(terms["seed_loss_change"]+terms["direct_gain"],
                                   terms["adaptation_change"])
            self.assertAlmostEqual(terms["acquisition_gain"]+terms["refinement_gain"],
                                   terms["axis_gain"])
        within, against = (out["decomposition"][label] for label in ("g1", "frozen"))
        self.assertAlmostEqual(within["direct_gain"], 20/3)
        self.assertAlmostEqual(within["seed_loss_change"], -20/3)
        self.assertAlmostEqual(against["adaptation_change"], -20/3)
        self.assertAlmostEqual(against["axis_gain"], 0)

    def test_disjoint_directions_failure_and_unused_group(self):
        h, rows, tables = inputs(negative=True)
        for arm in axes.ARMS:
            h[f"1-{arm}"][0].update(generator=None, error="timeout")
        rows.append(group(61))
        out = axes.analyse(h, rows, tables)
        self.assertEqual(out["panel"]["omitted"], 1)
        self.assertEqual(out["availability"]["active"][5]["raw_unavailable"], 1)
        self.assertEqual(out["tables"]["raw_generator"]["1-active"],
                         out["tables"]["zero"]["1-active"])
        self.assertNotEqual(out["tables"]["raw_generator"]["3-active"],
                            out["tables"]["zero"]["3-active"])
        # Swapping calibration and test within a pair leaves one paired loss.
        self.assertEqual(len(out["tables"]["axis"]["6-active"][5]), 30)
        self.assertEqual(out["tables"]["axis_gain"]["6-active"][5][0], -2.5)
        a, b = rows[:2]
        a["reviews"], b["reviews"] = b["reviews"], a["reviews"]
        self.assertEqual(out, axes.analyse(h, rows, tables))

    def test_history_and_loss_alignment(self):
        h, rows, tables = inputs()
        with self.assertRaisesRegex(ValueError, "same pairs"):
            axes.analyse(h, rows[:-2], tables)
        wrong = deepcopy(h)
        wrong["2-active"][0]["generator"] = GATE
        with self.assertRaisesRegex(ValueError, "share"):
            axes.analyse(wrong, rows, tables)
        wrong = deepcopy(h)
        wrong["5-active"][2]["retained"] = None
        with self.assertRaisesRegex(ValueError, "disappear"):
            axes.analyse(wrong, rows, tables)
        tables["adaptation"]["1-state"][5][0] = 1
        with self.assertRaisesRegex(ValueError, "Inconsistent seed"):
            axes.analyse(h, rows, tables)
