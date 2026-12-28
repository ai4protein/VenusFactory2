"""Synthetic fixed-stack approval diagnostics without writer or held data."""
from copy import deepcopy
import json
from unittest import TestCase

from approval_probe import probe


BASE = dict(offer="c", restore=0)
OLD = dict(offer="c", restore=1)


def panel(zeros):
    # Six targets per group. Only their final triplet differs.
    targets = [[0, 3, 3, 0 if i < zeros else 3] for i in range(12)]
    rows = []
    for j in (0, 6):
        rows.extend([[0, 3, 3, 2] for _ in range(6)])
        rows.extend(targets[j:j+6])
    return dict(train=[[0]*4 for _ in range(36)], approval=rows)


def total(program, zeros):
    # Direct per-paper losses. r=.2, c=.5, recent=.8, own=.5.
    ticks = (24, 24) if program == OLD else (96, 60)
    return sum(3*(zeros*p*p + (12-zeros)*(120-p)**2) for p in ticks)


def event(choice, stack, submitted, zeros):
    costs = dict(hold=total(stack[-1], zeros))
    if len(stack) > 1:
        costs["return"] = total(stack[-2], zeros)
    if submitted:
        costs["adopt"] = total(submitted, zeros)
    result = stack[:-1] if choice == "return" else stack+[submitted] if choice == "adopt" else stack
    return dict(choice=choice, active=result[-1], depth=len(result), submitted=submitted, totals=costs)


def fixture():
    dev = [panel(n) for n in (7, 0, 12, 0)]
    programs = []
    for line in (2, 0, 1):
        updates = [event("adopt", [BASE], OLD, 7)]
        if line == 2:
            updates += [event("failed", [BASE, OLD], None, 0),
                        event("hold", [BASE, OLD], OLD, 12)]
        else:
            updates += [event("return", [BASE, OLD], BASE, 0),
                        event("adopt", [BASE], OLD, 12)]
        updates.append(event("return", [BASE, OLD], BASE, 0))
        programs.append(dict(arm="paired", line=line, start=BASE, updates=updates))
    # A non-paired arm must never be scored.
    programs.append(dict(arm="permuted"))
    return dev, programs


class ApprovalProbeTests(TestCase):
    def test_target_and_group_deletions_are_fixed_parent_diagnostics(self):
        data = fixture()
        before = deepcopy(data)
        report = probe(*data)
        self.assertEqual(before, data)
        self.assertEqual(json.loads(json.dumps(report)), report)
        first, second, third, fourth = report["waves"]
        self.assertEqual([g["target_hits"] for g in first["groups"]], [0, 15])
        self.assertEqual([g["support_rate"] for g in first["groups"]], [2/3, 2/3])
        self.assertEqual([g["target_rate"] for g in first["groups"]], [0, 5/6])
        for line in first["lines"]:
            self.assertEqual(line["choice"], "adopt")
            self.assertEqual(line["group_gains"]["adopt"], [405, -345])
            self.assertEqual(line["gains"]["adopt"], 30)
            self.assertEqual(line["different_targets"]["adopt"], 12)
            self.assertEqual(line["loss"]["hold"] - line["loss"]["adopt"], 30)
            self.assertEqual(line["without_target"], {"hold": 7, "return": 0, "adopt": 5, "failed": 0})
            self.assertEqual(line["without_group"], ["hold", "adopt"])
        self.assertEqual(first["summary"]["target_sensitive_slots"], 3)
        self.assertEqual(first["summary"]["group_sensitive_slots"], 3)
        # The original adoption remains in force even where a deletion would veto it.
        self.assertEqual(second["lines"][0]["versions"], {"hold": 1, "return": 0, "adopt": 2})
        self.assertEqual(third["lines"][0]["versions"], {"hold": 0, "adopt": 3})
        self.assertEqual(fourth["lines"][0]["versions"], {"hold": 3, "return": 0, "adopt": 4})
        self.assertEqual(fourth["lines"][2]["versions"], {"hold": 1, "return": 0, "adopt": 4})

    def test_failed_slot_can_score_but_cannot_take_the_predecessor(self):
        report = probe(*fixture())
        second = report["waves"][1]
        failed = second["lines"][2]
        self.assertEqual(failed["gains"], {"hold": 0, "return": 495})
        self.assertEqual(failed["choice"], "failed")
        self.assertEqual(failed["active"], 1)
        self.assertEqual(failed["without_target"]["failed"], 12)
        self.assertEqual(failed["without_group"], ["failed", "failed"])
        # In the other lines a tied proposal loses to the predecessor.
        self.assertEqual(second["lines"][0]["without_target"]["return"], 12)
        self.assertEqual(second["lines"][0]["without_group"], ["return", "return"])
        summary = report["overall"]
        self.assertEqual(summary["slots"], 12)
        self.assertEqual(summary["chosen"], {"hold": 1, "return": 5, "adopt": 5, "failed": 1})
        self.assertEqual(summary["available"], {"hold": 12, "return": 7, "adopt": 11})
        self.assertEqual(summary["eligible"], {"hold": 12, "return": 6, "adopt": 11})
        self.assertEqual(sum(summary["without_target"].values()), 144)
        self.assertEqual(sum(summary["without_group"].values()), 24)
        self.assertEqual(summary["different_predictions"]["adopt"], 10)

    def test_memory_remains_complete_when_one_target_is_omitted(self):
        dev, programs = fixture()
        # n is six on every target. Deleting any one of the supports instead
        # would make the first offer behave like its parent.
        for block in dev:
            for j in (0, 12):
                for k in range(6):
                    block["approval"][j+k] = [0, 3, 3, 0]
        for p in programs[:3]:
            for item in p["updates"]:
                for k in ("submitted", "active"):
                    if item[k] == OLD:
                        item[k] = dict(offer="c", restore=["sub", "n", 5])
        first = probe(dev, programs)["waves"][0]
        self.assertEqual(first["summary"]["without_target"]["hold"], 21)
        self.assertEqual(first["summary"]["without_target"]["adopt"], 15)

    def test_inconsistent_record_fails_closed(self):
        for key, value in (("choice", "hold"), ("totals", {}), ("depth", 1),
                           ("active", BASE), ("submitted", None)):
            dev, programs = fixture()
            programs[0]["updates"][0][key] = value
            with self.assertRaises(ValueError):
                probe(dev, programs)
        dev, programs = fixture()
        programs[2]["line"] = 0
        with self.assertRaises(ValueError):
            probe(dev, programs)
        dev, programs = fixture()
        dev[2]["approval"].pop()
        with self.assertRaises(ValueError):
            probe(dev, programs)
