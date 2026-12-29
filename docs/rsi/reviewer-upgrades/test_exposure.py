"""Synthetic prompt histories only. No stored reports or author receipts."""

from copy import deepcopy
from hashlib import sha256
import json
import unittest

from exposure import summarize


def digest(obj):
    return sha256(json.dumps(obj, separators=(",", ":"), sort_keys=True).encode()).hexdigest()


def synthetic():
    feedback, logs = [], []
    reports = {}
    for wave in range(1, 5):
        for block in range(8):
            for shift in range(3):
                arm = ("matched", "reassigned", "absent")[(wave + block + shift - 1) % 3]
                case = f"upgrade-{block}-{arm}-{wave}"
                visible = ([3, 2, 5], [6, 6, 3], [8, 2, 1], [5, 6, 3])[wave - 1]
                if arm == "reassigned":
                    visible = [22, 24, 26]
                native = ({}, {"0": [27, 3, 2, 0]}, {"0": [15, 0, 0, 0], "1": [12, 0, 0, 0]},
                          {"0": [9, 1, 0, 0], "1": [18, 4, 3, 6]})[wave - 1]
                summary = None if arm == "absent" else dict(
                    exposed=visible, acting=native, gate={"errors": [128, 108, 205]})
                history = reports.setdefault((arm, block), [])
                history.append(summary)
                feedback.append(dict(case=case, wave=wave, request=digest(case),
                                     displayed=digest(history), summary=summary))
                status = "valid"
                if wave == 2:
                    status = "invalid_expression" if block % 2 else "failed_delivery"
                logs.append(dict(case=case, arm=arm, block=block, generation=wave, status=status,
                                 changed_gate=wave in (1, 4), changed_review=wave == 3))
    return feedback, {"logs": logs}


def series(rows, block=0, arm="matched"):
    return [r for r in rows if r["case"].startswith(f"upgrade-{block}-{arm}-")]


def refresh(entries):
    for i, row in enumerate(entries):
        row["displayed"] = digest([r["summary"] for r in entries[:i + 1]])


class ExposureTests(unittest.TestCase):
    def test_cumulative_reports_count_only_once_on_first_display(self):
        feedback, proposals = synthetic()
        original = deepcopy((feedback, proposals))
        result = summarize(feedback, proposals)
        self.assertEqual((feedback, proposals), original)
        self.assertEqual(result["eligible"], [True, True, True])
        self.assertEqual(result["arms"]["matched"]["minimum"], [8, 8, 8])
        for block in result["arms"]["matched"]["blocks"]:
            self.assertEqual(block["exposed"], [22, 16, 12])
            self.assertEqual(block["valid_exposed"], [16, 10, 9])
            self.assertEqual(block["changed_gate_exposed"], [8, 8, 8])
            self.assertEqual([r["valid"] for r in block["waves"]], [True, False, True, True])
            self.assertEqual([r["changed_gate"] for r in block["waves"]], [True, False, False, True])
        self.assertEqual(result, json.loads(json.dumps(result, allow_nan=False)))
        self.assertEqual(result, summarize(feedback[::-1], {"logs": proposals["logs"][::-1]}))

    def test_one_block_cannot_borrow_exposures_from_other_blocks_or_arms(self):
        feedback, proposals = synthetic()
        entries = series(feedback, 7)
        entries[-1]["summary"]["exposed"][2] -= 1
        refresh(entries)
        result = summarize(feedback, proposals)
        self.assertEqual(result["eligible"], [True, True, False])
        self.assertEqual(result["arms"]["matched"]["minimum"], [8, 8, 7])
        self.assertEqual(result["arms"]["reassigned"]["minimum"], [44, 48, 52])
        # A new valid attempt does not retroactively credit a prior failed call.
        series(proposals["logs"], 7)[-1]["changed_gate"] = False
        result = summarize(feedback, proposals)
        self.assertEqual(result["arms"]["matched"]["minimum"], [3, 2, 5])
        self.assertEqual(result["eligible"], [False, False, False])

    def test_draft_gate_and_acting_versions_are_distinct(self):
        feedback, proposals = synthetic()
        block = summarize(feedback, proposals)["arms"]["matched"]["blocks"][0]
        self.assertEqual([r["draft_version"] for r in block["waves"]], [0, 1, 1, 3])
        self.assertEqual([r["gate_version"] for r in block["waves"]], [0, 1, 1, 1])
        self.assertEqual(block["by_gate"]["0"]["exposed"], [3, 2, 5])
        self.assertEqual(block["by_gate"]["1"]["exposed"], [19, 14, 7])
        self.assertEqual(block["by_gate"]["1"]["changed_gate_exposed"], [5, 6, 3])
        self.assertEqual(block["by_gate"]["4"]["exposed"], [0, 0, 0])
        self.assertEqual(block["acting"]["0"], [51, 4, 2, 0])
        self.assertEqual(block["acting"]["1"], [30, 4, 3, 6])
        self.assertEqual(block["acting"]["4"], [0, 0, 0, 0])
        self.assertEqual([r["displayed"] for r in block["waves"]],
                         [r["displayed"] for r in series(feedback)])
        block["waves"][-1]["acting"]["1"][0] = 0
        self.assertEqual(series(feedback)[-1]["summary"]["acting"]["1"][0], 18)

    def test_first_native_restore_feedback_at_g3(self):
        feedback, proposals = synthetic()
        entries = series(feedback)
        series(proposals["logs"])[1]["status"] = "valid"
        entries[2]["summary"]["acting"]["1"][-1] = 3
        refresh(entries)
        block = summarize(feedback, proposals)["arms"]["matched"]["blocks"][0]
        self.assertEqual(block["acting"]["1"][-1], 9)
        self.assertEqual(block["changed_gate_exposed"][2], 8)

    def test_absent_arm_has_no_reported_exposure(self):
        data = synthetic()
        result = summarize(*data)
        absent = result["arms"]["absent"]
        self.assertEqual(absent["minimum"], [0, 0, 0])
        for block in absent["blocks"]:
            self.assertEqual(block["exposed"], [0, 0, 0])
            self.assertTrue(all(v == [0]*4 for v in block["acting"].values()))
            for row in block["waves"]:
                self.assertEqual(row["displayed"], digest([None] * row["generation"]))
        entries = series(data[0], arm="absent")
        entries[0]["summary"] = {"acting": {}, "exposed": [0]*3}
        refresh(entries)
        with self.assertRaises(ValueError):
            summarize(*data)

    def test_duplicate_missing_and_misbound_events(self):
        feedback, proposals = synthetic()
        for rows in (feedback, proposals["logs"]):
            last = rows.pop()
            with self.assertRaises(ValueError):
                summarize(feedback, proposals)
            rows.append(rows[0])
            with self.assertRaises(ValueError):
                summarize(feedback, proposals)
            rows[-1] = last
        for row, field, value in ((feedback[0], "displayed", digest([])), (feedback[0], "wave", True),
                                  (proposals["logs"][0], "arm", "absent"),
                                  (proposals["logs"][0], "block", False),
                                  (proposals["logs"][0], "generation", 2),
                                  (proposals["logs"][0], "status", "failed_delivery"),
                                  (proposals["logs"][0], "changed_gate", 1)):
            saved, row[field] = row[field], value
            with self.assertRaises(ValueError):
                summarize(feedback, proposals)
            row[field] = saved

    def test_reject_impossible_native_versions_and_counts(self):
        for i, field, value in ((0, "acting", {"0": [27, 0, 0, 0]}),
                                (1, "acting", {"0": [27, 0, 0, 1]}),
                                (1, "acting", {"1": [27, 0, 0, 0]}),
                                (2, "acting", {"0": [26, 0, 0, 0]}),
                                (3, "acting", {"2": [27, 0, 0, 0]}),
                                (3, "acting", {"0": [27, 14, 14, 0]}),
                                (1, "exposed", [0, True, 0]), (1, "exposed", [0, -1, 1]),
                                (1, "exposed", [28, 2, 1]), (1, "exposed", [0, 1])):
            feedback, proposals = synthetic()
            entries = series(feedback)
            entries[i]["summary"][field] = value
            refresh(entries)
            with self.assertRaises(ValueError):
                summarize(feedback, proposals)


if __name__ == "__main__":
    unittest.main()
