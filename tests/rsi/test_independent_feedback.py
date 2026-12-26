"""Offline audit tests. All observations and responses are synthetic."""
from __future__ import annotations

import contextlib
import csv
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.evidence_lab import independent_feedback as audit


def synthetic_archive(base, *, original=False):
    """Use the service's arithmetic only to create an independent fixture to audit."""
    from scripts.evidence_lab import run_feedback as runner

    design = None
    if original:
        from scripts.evidence_lab import original as design
        base.mkdir()
    source = base.parent if original else base
    panels = {p: [p + str(i) for i in range(3)] for p in "AB"}
    (base / "PROTOCOL.md").write_text("Synthetic archive for an offline test.\n", encoding="utf8")
    with (source / "records.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["id", "year", "field", "journal", "words", "colon", "question",
                         "references", "supplement", "panel"])
        for panel, fields in panels.items():
            for year in range(2015, 2026):
                for index, field in enumerate(fields):
                    for i in range(100):
                        long_title = int(i >= 50)
                        label = int((index == 1) != long_title)
                        writer.writerow([f"{field}-{year}-{i}", year, field, f"j{i % 13}", 2 + i,
                                         i % 2, i % 19 == 0 and 1 or 0, label, int((i + year) % 5 < 2), panel])
    sha = audit.sha((source / "records.csv").read_bytes())
    (source / "provenance.json").write_text(json.dumps({"panels": panels, "sha256": sha}), encoding="utf8")

    def fake(row, prompt, fields, *, evidence):
        if not evidence:
            raise AssertionError("Not an evidence task")
        g = int(row["id"].split("-")[-2])
        if g == 2 and row["id"].endswith("-masked"):
            row["error"] = "timeout"
            return None
        row.update(input_tokens=11, output_tokens=4, total_tokens=15)
        if g == 3 and row["id"].endswith("-visible"):
            return "invalid json"
        prior = {1: 24, 2: 16, 3: 24, 4: 8}[g]
        spec = {"partitions": ["words+field", "words", "colon", "question"],
                "quantile": 0.5, "prior": prior, "threshold": 0.3, "risk": 0.0}
        if g == 3 and ("-2-" in row["id"] or original and "supplement" in row["id"]):
            spec["prior"] = 12
        return json.dumps({"hypothesis": "A synthetic effect.", "falsifier": "A negative gain.",
                           "rationale": "Assess a joint stratum.", "program": json.dumps(spec)})

    with contextlib.redirect_stdout(io.StringIO()):
        paths, receipts = runner.run(base=base, complete=fake, workers=1, design=design)
    if not (base / "locked.json").is_file():
        raise AssertionError("Fixture not locked")
    slots = set()
    with (base / "decisions.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["slot", "decision", "reason", *audit.METRICS])
        writer.writeheader()
        for (task, arm), history in paths.items():
            rows = runner.fb.load(source, *task[:2], locked=True)
            for h in history:
                if h["slot"] in slots:
                    continue
                slots.add(h["slot"])
                ref = h["parent"]
                alt = ref if h["decision"] == "failed" else h["proposed"]
                metric = runner.fb.measure
                writer.writerow(dict(slot=h["slot"], decision=h["decision"], reason=h["reason"],
                                     gate_gain=h["gate"]["gain"], audit_gain=h["audit"]["gain"],
                                     gate_z=h["rule"]["gate_z"], audit_z=h["rule"]["audit_z"],
                                     next_gain=metric(rows, h["audit"]["year"] + 1, ref, alt)["gain"],
                                     proposal_gain=metric(rows, 2025, ref, alt)["gain"],
                                     active_gain=metric(rows, 2025, runner.fb.engine.FOUNDER, h["active"])["gain"]))
    return receipts


class IndependentAuditTests(unittest.TestCase):
    def test_original_arm_replays_its_own_schedule_prompt_and_active_path(self):
        with TemporaryDirectory() as folder:
            base = Path(folder) / "original"
            receipts = synthetic_archive(base, original=True)
            self.assertEqual(len(receipts), 28)
            # The original sample lives in the parent. Never consume a substitute.
            (base / "records.csv").write_text("not the locked sample", encoding="utf8")
            report = audit.audit(base, original=True)
            self.assertEqual(report["slots"], 28)
            self.assertEqual(report["decisions"]["failed"], 10)
            self.assertGreater(report["decisions"]["accept"], 0)
            self.assertEqual(report["known_tokens"], 24 * 15)
            self.assertEqual(report["unknown_usage"], 4)
            self.assertEqual(set(report["max_abs_error_by_metric"]), set(audit.METRICS))
            self.assertLessEqual(report["max_abs_error"], 1e-12)
            with self.assertRaisesRegex(ValueError, "Slot assignment mismatch"):
                audit.locked_inputs(base)
            name, row = next(iter(receipts.items()))
            with self.assertRaisesRegex(ValueError, "instruction prefix"):
                audit.check_prompt(name, row, {})
            plan = base / "dispatch.json"
            lock = base / "locked.json"
            dispatch = audit.loads(plan.read_bytes())
            dispatch["inputs"]["original.py"] = "invalid"
            plan.write_text(json.dumps(dispatch), encoding="utf8")
            frozen = audit.loads(lock.read_bytes())
            frozen["plan"] = audit.sha(plan.read_bytes())
            lock.write_text(json.dumps(frozen), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "Locked input mismatch"):
                audit.locked_inputs(base, original=True)

    def test_original_ignores_journal_sensitivity_but_not_its_parent_threshold(self):
        gate = {"gain": 0.2, "se": 0.1}
        audit_only = {"gain": 1e-10, "se": 0.1, "worst_drop": -0.1}
        self.assertEqual(audit.decide(None, gate, audit_only, 1, 0, original=True), ("accept", "replicated"))
        self.assertEqual(audit.decide(None, gate, audit_only, 1, 0), ("rollback", "journal_sensitive"))
        self.assertEqual(audit.decide(None, gate, audit_only, 2, 0, original=True), ("reject", "gate_uncertain"))
        self.assertEqual(audit.decide(None, gate, {"gain": 1e-12}, 1, 0, original=True),
                         ("rollback", "audit_no_gain"))

    def test_unlocked_data_remain_closed(self):
        with TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "not locked"):
                audit.audit(Path(folder))

    def test_complete_synthetic_archive_and_receipt_corruption(self):
        with TemporaryDirectory() as folder:
            base = Path(folder)
            receipts = synthetic_archive(base)
            result = audit.audit(base)
            self.assertEqual(result["slots"], 56)
            self.assertGreater(result["decisions"]["accept"], 0)
            self.assertEqual(result["decisions"]["failed"], 20)
            self.assertEqual(result["known_tokens"], 48 * 15)
            self.assertEqual(result["unknown_usage"], 8)
            self.assertLessEqual(result["max_abs_error"], 1e-12)
            name = next(iter(receipts))
            path = base / "calls" / (name + ".json")
            row = receipts[name]
            row["total_tokens"] += 1
            path.write_text(json.dumps(row), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "receipt digest"):
                audit.locked_inputs(base)
            lock = json.loads((base / "locked.json").read_bytes())
            lock["attempts"][name] = audit.sha(path.read_bytes())
            (base / "locked.json").write_text(json.dumps(lock), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "token mismatch"):
                audit.locked_inputs(base)

    def test_masking_and_precision(self):
        expected = {"trials": [], "profile": {"overall": {"n": 300}}, "threshold": 0.25}
        for patch in ({"trials": [{"gain": 1.0}]}, {"extra": "unplanned"}, {"threshold": float("nan")},
                      {"threshold": 0.250000000002}, {"threshold": True}):
            with self.assertRaises(ValueError):
                audit.compare(expected, {**expected, **patch}, "masked")

    def test_decision_boundaries(self):
        clear = {"gain": 0.2, "se": 0.1, "worst_drop": 0.05}
        for gate, followup, expected in [
            ({"gain": 1e-12}, {}, ("reject", "gate_no_gain")),
            ({"gain": 0.1}, {}, ("reject", "gate_uncertain")),
            ({}, {"gain": 0}, ("rollback", "audit_no_gain")),
            ({}, {"worst_drop": 0}, ("rollback", "journal_sensitive")),
            ({}, {"gain": 0.1}, ("rollback", "audit_uncertain")),
            ({}, {}, ("accept", "replicated")),
        ]:
            self.assertEqual(audit.decide(None, {**clear, **gate}, {**clear, **followup}, 1, 1), expected)

    def test_prior_vetoed_positive_gate_updates_margin(self):
        trials = [{"decision": "reject", "gate": {"gain": 0.1}, "audit": {"gain": -0.1}},
                  {"decision": "failed", "gate": {"gain": 0}, "audit": {"gain": 0}}]
        self.assertEqual(audit.limits(trials, {"threshold": 0.7}), (0.7, 4 / 3))

    def test_duplicates_nonfinite_and_invalid_csv(self):
        with self.assertRaises(ValueError):
            audit.loads('{"id":1,"id":2}')
        with TemporaryDirectory() as folder:
            path = Path(folder) / "decisions.csv"
            row = {"decision": "reject", "reason": "gate_no_gain", **dict.fromkeys(audit.METRICS, 0.0)}
            expected = {"first": row}
            for copies, change in [(2, {}), (0, {}), (1, {"next_gain": "NaN"}),
                                   (1, {"decision": "accept"}), (1, {"active_gain": 1.1e-12})]:
                with path.open("w", encoding="utf8", newline="") as stream:
                    writer = csv.DictWriter(stream, fieldnames=["slot", *row])
                    writer.writeheader()
                    for _ in range(copies):
                        writer.writerow({"slot": "first", **row, **change})
                with self.assertRaises(ValueError):
                    audit.check_table(path, expected)


if __name__ == "__main__":
    unittest.main()
