"""Synthetic numerical feedback and receipts only."""

from contextlib import nullcontext
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import transfer_author as run
import transfer_study as study
import transfer_log as log
from experience import shape
from test_transfer_delivery import Local, METHOD, exercise
from transport import digest, lines, pack, write


class Sample:
    def __init__(self, number):
        self.n = number

    def describe(self, proposals):
        row = shape()
        row["utility"][0] = self.n
        row["utility"][1] = len(proposals)
        return row


WAVES = [(Sample(i), Sample(i + 10)) for i in range(1, 6)]


class TestStudy(unittest.TestCase):
    def setUp(self):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.base = Path(holder.name).resolve()
        self.endpoint = Local()
        self.prompts = {}
        self.records = []

    def simulate(self, issues=None):
        issues = issues or {}

        def send(batch):
            replay = []
            for job in batch:
                name, text, *_ = job
                self.prompts[name] = text
                p = self.base / (name + ".json")
                write(p, exercise(name, text, *issues.get(name, ("valid", True))))
                row = log.project(self.endpoint, job, p)
                self.records.append(row)
                replay.append(row)
            return replay

        return send

    def test_order_and_equal_chances(self):
        self.assertEqual(list(study.schedule("transfer")), list(study.writers.schedule()))
        self.assertEqual(len(list(study.schedule("successor"))), 8)
        for phase in ("transfer", "successor"):
            for wave in study.schedule(phase):
                self.assertEqual(sorted(v[1] for v in wave), sorted(study.ARMS))
                self.assertEqual(len({(k, g) for k, _, g in wave}), 1)
        self.assertEqual(
            len({log.directory(p) for p in (study.FIRST, study.NEXT)} | {study.writers.RESERVED}), 3
        )

    def test_histories_and_no_cross_arm_transfer(self):
        result = study.generate(
            study.FIRST,
            WAVES[:4],
            self.simulate({"transfer-2-reassigned-3": ("invalid_expression", True)}),
        )
        fifth = study.generate(study.NEXT, WAVES[4:], self.simulate(), result)
        self.assertEqual(len(fifth[0]), 24)
        self.assertTrue(fifth[1]["accounting"]["advance"])
        for name, text in self.prompts.items():
            phase, b, arm, g = name.split("-")
            prompt = study.FIFTH if phase == study.NEXT else study.writers.PROMPT
            shared = prompt.read_text("ascii")
            self.assertTrue(text.startswith(shared))
            data = json.loads(text[len(shared) :])
            self.assertEqual(len(data["offers"]), int(g) - 1)
            self.assertEqual(len(data["reports"]), int(g))
            self.assertEqual(data["available"], int(arm != "absent"))
            for i, row in enumerate(data["reports"]):
                if arm == "absent":
                    self.assertEqual(row, study.coded(shape()))
                else:
                    offset = 10 if arm == "reassigned" else 0
                    self.assertEqual(int(row["utility"][0]), i + 1 + offset)
                    self.assertEqual(int(row["utility"][1]), i)
            for i, proposal in enumerate(data["offers"], 1):
                self.assertEqual(proposal is None, (b, arm, i) == ("2", "reassigned", 3))

    def test_no_fifth_if_ineligible(self):
        history = study.generate(
            study.FIRST,
            WAVES[:4],
            self.simulate({"transfer-7-reassigned-4": ("failed_delivery", False)}),
        )
        with self.assertRaises(ValueError):
            run.eligible(history)
        with self.assertRaises(ValueError):
            study.generate(study.NEXT, WAVES[4:], self.simulate(), history)
        self.assertEqual(len(self.prompts), 96)
        self.assertEqual(len(history[2]), 1)

    def test_group_minimum_and_wave_minimum_are_distinct(self):
        study.generate(study.FIRST, WAVES[:4], self.simulate())

        def valid(failed):
            seq = deepcopy(self.records)
            for row in seq:
                if row["case"] in failed:
                    row.update(status="invalid_expression", rule=None)
            return study.gate(study.FIRST, seq)["advance"]

        slots = [f"transfer-{i}-matched-{g}" for g in (1, 2, 3) for i in range(4)]
        self.assertTrue(valid(slots[:8]))
        self.assertFalse(valid(slots[:9]))
        self.assertFalse(valid(slots[:4] + ["transfer-4-matched-1"]))

    def test_last_minimum(self):
        history = study.generate(study.FIRST, WAVES[:4], self.simulate())
        study.generate(study.NEXT, WAVES[4:], self.simulate(), history)
        rows = self.records[96:]
        for i, row in enumerate([r for r in rows if "-absent-" in r["case"]]):
            row.update(status="invalid_expression", rule=None)
            self.assertIs(study.gate(study.NEXT, rows)["advance"], i < 2)

    def test_counter_and_receipt_validation(self):
        study.generate(study.FIRST, WAVES[:4], self.simulate())
        rows = self.records
        with self.assertRaises(ValueError):
            study.gate(study.FIRST, rows[::-1])
        cases = [
            dict(receipt_digest=rows[1]["receipt_digest"]),
            dict(deadline=720),
            dict(usage=dict(rows[0]["usage"], input_tokens=7)),
            dict(usage=dict(rows[0]["usage"], cached_input_tokens=100)),
            dict(issues=["unexpected_tool"], status="failed_delivery", rule=None),
            dict(requested="other"),
            dict(total_source="unknown"),
            dict(seconds=float("inf")),
            dict(raw="not a projection"),
        ]
        for change in cases:
            with self.subTest(fields=list(change)), self.assertRaises(ValueError):
                study.gate(study.FIRST, [dict(rows[0], **change), *rows[1:]])

    def test_private_reconstruction_veto_precedes_any_reservation(self):
        with (
            patch.object(run.review, "guarded", side_effect=ValueError("recheck veto")),
            patch.object(run.writers, "check_environment") as meter,
            patch.object(log, "directory", return_value=self.base / "unpermitted"),
            self.assertRaisesRegex(ValueError, "recheck veto"),
        ):
            run.author(study.FIRST, METHOD, lambda: METHOD, WAVES[:4])
        meter.assert_not_called()
        self.assertFalse((self.base / "unpermitted").exists())
        self.assertEqual(len(self.endpoint.called), 0)

    def test_private_and_public_replay(self):
        phase = study.FIRST
        here = self.base / "public"
        here.mkdir()
        private = self.base / "test"
        with (
            patch.object(study, "ROOT", here),
            patch.object(run, "ROOT", here),
            patch.object(log, "directory", return_value=private),
            patch.object(run, "no_late"),
            patch.object(run.blind, "ROOT", here),
            patch.object(run.review, "guarded", return_value=METHOD) as checked,
            patch.object(run.writers, "check_environment", return_value=self.endpoint),
            patch.object(log, "explicit_totals", return_value=nullcontext()),
        ):
            run.author(phase, METHOD, lambda: METHOD, WAVES[:4])
            self.assertEqual(len(self.endpoint.called), 96)
            checked.assert_called_once_with()
            # An interrupted export may leave a matching prefix. A mismatch is terminal.
            for index in range(2):
                first = study.files(phase)[index]
                first.write_bytes(study.files(phase, True)[index].read_bytes())
            run.transfer_files(phase, METHOD, lambda: METHOD, WAVES[:4])
            self.assertTrue(run.read_archive(phase, METHOD)["advance"])
            self.assertEqual(len(self.endpoint.called), 96)
            self.assertNotIn(b'"prompt":', study.files(phase)[0].read_bytes())
            with self.assertRaises(ValueError):
                run.author(phase, METHOD, lambda: METHOD, WAVES[:4])
            first = study.files(phase)[1]
            rows = lines(first)
            rows[1]["prompt_digest"] = digest(b"testing")
            first.write_bytes(b"".join(map(pack, rows)))
            with self.assertRaises(ValueError):
                study.verify(phase, METHOD, WAVES[:4])
            with self.assertRaises(ValueError):
                run.read_archive(phase, METHOD)

    def test_later_parent_is_required_before_reservation(self):
        with (
            patch.object(run, "ROOT", self.base),
            patch.object(run, "no_late"),
            patch.object(log, "directory", return_value=self.base / "unpermitted"),
        ):
            with self.assertRaises(ValueError):
                run.author(study.NEXT, METHOD, lambda: METHOD, WAVES[-1:], ({}, {}, {}))
        self.assertFalse((self.base / "unpermitted").exists())

    def test_unmatched_prefix_cannot_be_overwritten(self):
        phase = study.NEXT
        here = self.base
        with (
            patch.object(study, "ROOT", here),
            patch.object(run, "ROOT", here),
            patch.object(log, "directory", return_value=here / "private"),
            patch.object(run, "no_late"),
            patch.object(run, "prerequisite"),
            patch.object(study, "verify", return_value=()),
        ):
            (here / "private").mkdir()
            for file in study.files(phase, True):
                write(file, {"test": True})
            dest = study.files(phase)
            write(dest[2], {"test": False})
            with self.assertRaises(ValueError):
                run.transfer_files(phase, METHOD, lambda: METHOD, WAVES[-1:])
            self.assertFalse(dest[0].exists() or dest[1].exists())
            self.assertEqual(dest[2].read_bytes(), pack({"test": False}))

    def test_disclosure_refused(self):
        with patch.object(run, "ROOT", self.base), patch.object(run.stop_receipt, "boundary"):
            run.no_late()
            write(self.base / "transfer_terminal.json", {})
            with self.assertRaises(ValueError):
                run.no_late()


if __name__ == "__main__":
    unittest.main()
