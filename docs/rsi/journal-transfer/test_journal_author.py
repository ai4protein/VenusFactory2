"""Synthetic numerical feedback and receipts only."""

from types import SimpleNamespace
from contextlib import nullcontext
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import journal_author as run
import journal_teacher as teacher
import journal_cohort as study
import transfer_log as log
from experience import shape
from test_transfer_delivery import Local, METHOD, exercise
from transport import digest, pack, write
import journal_packet as packets
import journal_client as client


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
        self.assertEqual(list(study.design.schedule("transfer")), list(study.writers.schedule()))
        self.assertEqual(len(list(study.design.schedule("successor"))), 8)
        for phase in ("transfer", "successor"):
            for wave in study.design.schedule(phase):
                self.assertEqual(sorted(v[1] for v in wave), sorted(study.ARMS))
                self.assertEqual(len({(k, g) for k, _, g in wave}), 1)
        self.assertEqual(
            len({study.directory(p) for p in (study.FIRST, study.NEXT)} | {study.writers.RESERVED}),
            3,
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
            prompt = study.FIFTH if phase == study.NEXT else study.PROMPT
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
            return study.design.gate(study.FIRST, seq)["advance"]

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
            self.assertIs(study.design.gate(study.NEXT, rows)["advance"], i < 2)

    def test_counter_and_receipt_validation(self):
        study.generate(study.FIRST, WAVES[:4], self.simulate())
        rows = self.records
        with self.assertRaises(ValueError):
            study.design.gate(study.FIRST, rows[::-1])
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
                study.design.gate(study.FIRST, [dict(rows[0], **change), *rows[1:]])

    def test_fixed_screen_sizes(self):
        entry = dict(available=True, paired_n=320)
        result = dict(qualified=True, target_n=137, screen=dict(decision=entry, approval=entry))
        self.assertEqual(run.screened(result)["target_n"], 137)
        for obj in (
            dict(result, qualified=1),
            dict(result, target_n=136),
            dict(result, target_n=138),
            dict(result, screen=dict(decision=entry)),
            dict(result, qualified=False),
        ):
            with self.assertRaises(ValueError):
                run.screened(obj)
        for key in result["screen"]:
            for change in (
                dict(paired_n=80),
                dict(paired_n=319),
                dict(paired_n=321),
                dict(available=False),
            ):
                bad = deepcopy(result)
                bad["screen"][key] = dict(entry, **change)
                with self.assertRaises(ValueError):
                    run.screened(bad)

    def test_rejected_parent_blocks_fifth_disclosure(self):
        archive = self.base / "archive.lock"
        write(archive, dict(advance=False))
        with (
            patch.object(run, "ROOT", self.base),
            patch.object(study, "ROOT", self.base),
            patch.object(study, "directory", side_effect=lambda k: self.base / k),
            patch.object(run, "ARCHIVE", archive),
            patch.object(teacher, "GRANT", self.base / "successor.lock"),
            patch.object(teacher, "TEACHER", self.base / "teacher.json"),
            patch.object(run, "seal", return_value=METHOD),
            patch.object(run, "read_archive", return_value=dict(advance=False)),
            patch.object(teacher.b, "labels") as protected,
            patch.object(run.writers, "check_environment") as meter,
            self.assertRaises(ValueError),
        ):
            teacher.disclose(digest(archive.read_bytes()))
        protected.assert_not_called()
        meter.assert_not_called()
        self.assertFalse((self.base / "teacher.json").exists())
        self.assertFalse((self.base / "successor.lock").exists())

    def test_teacher_components(self):
        expected = set(range(404, 500))
        with patch.object(teacher.b, "load", return_value={"counts": [500, 161]}):
            for keys in (expected, expected - {404}, (expected - {499}) | {403}, expected | {500}):
                a = {k: None for k in keys}
                with patch.object(teacher.capacity, "inputs", return_value=(a, a)):
                    if keys == expected:
                        found = teacher.positions(None, None)[0]
                        self.assertEqual([len(g) for g in found["learn"]], [4] * 4)
                        self.assertEqual(len(found["assess"]), 80)
                    else:
                        with self.assertRaises(ValueError):
                            teacher.positions(None, None)

    def test_same_families_distinct_inputs(self):
        for phase in log.COHORTS:
            self.assertNotEqual(study.directory(phase), log.directory(phase))
            self.assertEqual(study.directory(phase).parent, study.ROOT.parents[3])
            self.assertFalse(study.directory(phase).is_relative_to(teacher.b.PRIVATE))
        for path in (study.PROMPT, study.FIFTH):
            body = path.read_text(encoding="ascii")
            self.assertIn("assessment on 80 journals", body)
            self.assertIn("subject headings", body)
            self.assertNotIn("citation context", body.lower())
            self.assertNotIn("PMID", body)
            self.assertEqual("final revision" in body, path == study.FIFTH)

    def test_ambiguous_stream_with_identical_counters_blocks_both_phases(self):
        baseline = study.generate(study.FIRST, WAVES[:4], self.simulate())
        study.generate(study.NEXT, WAVES[4:], self.simulate(), baseline)
        for phase, records in ((study.FIRST, self.records[:96]), (study.NEXT, self.records[96:])):
            self.assertTrue(study.gate(phase, records)["turn_integrity"])
            for issue in (
                "duplicate_turn",
                "invalid_thread",
                "after_completion",
                "invalid_completion",
                "missing_start",
                "unexpected_message",
                "invalid_event",
                "event_limit",
                "pipe_out",
                "unknown_issue",
            ):
                bad = [
                    dict(records[0], issues=[issue], status="failed_delivery", rule=None),
                    *records[1:],
                ]
                with self.subTest(phase=phase, issue=issue):
                    metrics = study.gate(phase, bad)
                    self.assertTrue(metrics["support"] and metrics["metered"])
                    self.assertFalse(metrics["turn_integrity"])
                    self.assertFalse(metrics["advance"])
                    self.assertEqual(metrics["ambiguous_slots"], [bad[0]["case"]])
            for issue in ("invalid_response", "oversize_response"):
                records2 = [
                    dict(records[0], issues=[issue], status="failed_delivery", rule=None),
                    *records[1:],
                ]
                self.assertTrue(study.gate(phase, records2)["advance"])

    def test_real_event_decoder_disambiguates_counter_repetition(self):
        meter = run.writers.adapter.runtime()
        usage = dict(input_tokens=10, output_tokens=5, total_tokens=15)
        one = {"type": "turn.completed", "usage": usage, "turn": {"usage": usage}}
        ans = {
            "type": "item.completed",
            "item": {
                "type": "agent_message",
                "text": json.dumps({k: "0" for k in run.writers.FIELDS}),
            },
        }
        for starts, ends in [(1, 1), (1, 2), (2, 1)]:
            event = meter.MeteredTurn()
            feed = (
                [{"type": "thread.started"}]
                + [{"type": "turn.started"}] * starts
                + [ans]
                + [one] * ends
            )
            for i, entry in enumerate(feed):
                event.observe(json.dumps(entry), i + 1.0)
            rec = dict(exit=0, raw=None, problems=[], error=None)
            event.finalize(rec, run.writers.FIELDS)
            self.assertEqual(rec["total_tokens"], 15)
            self.assertEqual(
                bool(set(rec["problems"]) - study.DELIVERY_FAILURES), starts + ends > 2
            )
            self.assertEqual(rec["raw"] is None, starts + ends > 2)

    def test_scope_requires_separate_authorization(self):
        def result(passes, integrity=True, metered=True, support=True):
            return (
                [],
                {
                    "accounting": dict(
                        advance=passes,
                        turn_integrity=integrity,
                        metered=metered,
                        support=support,
                        ambiguous_slots=[] if integrity else ["x"],
                    )
                },
                [],
            )

        with (
            patch.object(run, "verify_first", return_value=result(False)) as parent,
            patch.object(teacher, "verified") as fifth,
        ):
            with self.assertRaises(ValueError):
                teacher.decision_scope()
            fifth.assert_not_called()
            parent.return_value = result(True)
            for r in (result(False, False), result(False, False, False), result(False)):
                fifth.return_value = r
                with self.assertRaises(ValueError):
                    teacher.decision_scope()
            for r in (result(False, metered=False), result(False, support=False)):
                fifth.return_value = r
                self.assertEqual(teacher.decision_scope(), 4)
            fifth.return_value = result(True)
            self.assertEqual(teacher.decision_scope(), 5)

    def test_complete_ledger_and_private_replay_in_both_phases(self):
        probe = {"cli": "codex-cli fake.1"}
        previous = None
        for phase, waves, total in [(study.FIRST, WAVES[:4], 96), (study.NEXT, WAVES[4:], 24)]:
            folder = self.base / phase
            guard = SimpleNamespace(folder=folder, can_send=False, turns=0)
            ep = Local()
            with (
                patch.object(study, "directory", return_value=folder),
                patch.object(client, "verify", return_value=(waves, previous)),
                patch.object(client, "authenticate"),
                patch.object(log, "explicit_totals", return_value=nullcontext()),
            ):
                client.run(phase, METHOD, probe, ep, guard)
                self.assertEqual(len(set(ep.called)), total)
                self.assertFalse(guard.can_send)
                outcome = study.verify(phase, METHOD, waves, previous, private=True)
            self.assertTrue(outcome[1]["accounting"]["advance"])
            self.assertEqual(
                outcome[1]["accounting"]["account"]["all"]["measured_only"]["total_tokens"],
                total * 15,
            )
            if phase == study.FIRST:
                previous = packets.history(study.NEXT, outcome)
                self.assertEqual(
                    pack(client.first_batch(study.NEXT, WAVES[4:], outcome)),
                    pack(client.first_batch(study.NEXT, WAVES[4:], previous)),
                )
                for k in ("extra", "unassigned"):
                    bad = deepcopy(previous)
                    bad[0][0]["summary"][k] = 1
                    with self.assertRaises(ValueError):
                        packets.history(study.NEXT, bad)
                bad = deepcopy(previous)
                absent = next(r for r in bad[0] if "-absent-" in r["case"])
                absent["summary"]["utility"][1] = 1
                with self.assertRaises(ValueError):
                    packets.history(study.NEXT, bad)

    def test_rejection_before_any_opening(self):
        with (
            patch.object(run, "ROOT", self.base),
            patch.object(study, "ROOT", self.base),
            patch.object(study, "directory", side_effect=lambda name: self.base / name),
        ):
            for i in (*run.CLOSED, "teacher.json", "successor.lock", "successor_archive.lock"):
                with TemporaryDirectory(dir=self.base) as tmp:
                    root = Path(tmp).resolve()
                    with patch.object(run, "ROOT", root):
                        write(root / i, {})
                        with self.assertRaises(ValueError):
                            run.not_exported(study.FIRST)

    def test_packet_recovers_exact_wave_order_and_rejects_mutation(self):
        table = {j: [[[83333 + j] * 4 for m in range(8)] for g in range(4)] for j in range(500)}
        packet = packets.encode(study.FIRST, table)
        recovered, waves, before = packets.unpack(study.FIRST, packet)
        self.assertIsNone(before)
        self.assertEqual(list(recovered), list(range(20, 404)))
        self.assertEqual(waves["waves"], teacher.b.a.role.group_sizes([500, 161])["waves"])
        self.assertEqual(pack(recovered), pack({j: table[j] for j in range(20, 404)}))
        for v in [True, 0, 83332, 1000001, 1.1, "x"]:
            damaged = json.loads(pack(packet))
            damaged["rows"][12][0][2][3] = v
            with self.assertRaises(ValueError):
                packets.unpack(study.FIRST, damaged)
        for d in [
            dict(packet, other="x"),
            dict(packet, phase=study.NEXT),
            dict(packet, rows=packet["rows"][:-1]),
            dict(packet, before=[]),
        ]:
            with self.assertRaises(ValueError):
                packets.unpack(study.FIRST, d)
