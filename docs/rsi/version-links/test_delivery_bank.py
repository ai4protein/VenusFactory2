"""Synthetic receipts only. No CLI process, personal material or service."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest
from unittest.mock import patch

import delivery
import delivery_bank as bank
import edits
from reader import digest, wire


SLOT = "r1-p0-common"
PROMPT = "private synthetic input"
PROGRAM = {"entry": ["sub", "u", 0.5], "keep": ["mul", "avg", "over"]}


def fake_row(slot=SLOT, prompt=PROMPT, *, program=None, error=None):
    response = {k: "private synthetic answer" for k in bank.FIELDS}
    response["program"] = json.dumps(PROGRAM if program is None else program)
    raw = json.dumps(response)
    row = dict(id=slot, prompt=prompt, prompt_sha256=digest(prompt),
               requested=delivery.MODEL, effort=delivery.EFFORT, timeout_limit=720,
               started="2026-01-01T00:00:00+00:00", finished="2026-01-01T00:00:04+00:00",
               seconds=4.0, exit=0, version="codex-cli 0.180.0-alpha.5.1",
               cost_usd=None, raw=None, error=None, problems=[],
               exception_type="private exception", unreviewed="private field")
    turn = delivery._Turn()
    events = [
        {"type": "thread.started"}, {"type": "turn.started"},
        {"type": "error", "message": "Reconnecting... private detail"},
        {"type": "item.completed", "item": {"type": "error", "severity": "warning",
          "message": "Falling back from WebSockets to HTTPS"}},
    ]
    if error == "timeout":
        row.update(exit=None, seconds=721., finished="2026-01-01T00:12:01+00:00")
    else:
        if error == "unexpected_tool":
            events.append({"type": "item.started", "item": {"type": "private command"}})
        events += [{"type": "item.completed", "item": {"type": "agent_message", "text": raw}},
                   {"type": "turn.completed", "usage": {"input_tokens": 21, "output_tokens": 6,
                                                        "cached_input_tokens": 0}}]
    for i, event in enumerate(events):
        turn.observe(json.dumps(event).encode(), (i+1) / 3)
    turn.finalize(row, bank.FIELDS, timeout=error == "timeout")
    return row


class BankTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.prompts = {SLOT: PROMPT}
        self.invoke = self.enterContext(patch.object(delivery, "invoke", side_effect=self.fake))

    @staticmethod
    def fake(path, slot, prompt, fields, *, timeout):
        if fields != bank.FIELDS or timeout != 720:
            raise AssertionError("Changed transport")
        delivery._save(path, fake_row(slot, prompt))

    def record(self, row, directory=None):
        directory = directory or self.folder
        delivery._save(directory / (row["id"] + ".json"), row)

    def run_wave(self, live=False, parse=json.loads):
        return bank.run(self.folder, self.prompts, live, parse)[SLOT]

    def test_concurrent_fresh_wave_and_exact_replay(self):
        wait = Barrier(3, timeout=10)

        def rendezvous(*args, **kwargs):
            wait.wait()
            self.fake(*args, **kwargs)

        self.invoke.side_effect = rendezvous
        prompts = {f"r1-p{i}-common": PROMPT+str(i) for i in range(3)}
        rows = bank.run(self.folder, prompts, True, json.loads)
        self.assertEqual(list(rows), list(prompts))
        self.assertNotIn("private", json.dumps(rows))
        for slot, row in rows.items():
            self.assertEqual(set(row), set(bank.PUBLIC) | {"receipt", "program", "formula_digest"})
            self.assertEqual(row["program"], PROGRAM)
            self.assertEqual(row["formula_digest"], digest(wire(PROGRAM)))
            self.assertEqual(row["prompt_sha256"], digest(prompts[slot]))
            self.assertEqual(row["receipt"], digest((self.folder/(slot+".json")).read_bytes()))
            self.assertEqual(row["total_tokens"], 27)
            self.assertEqual(row["cached_input_tokens"], 0)
            self.assertIsNone(row["reasoning_output_tokens"])
            self.assertEqual(row["reconnections"], 1)
            self.assertTrue(row["https_retry"])
        for live in (True, False):
            self.assertEqual(bank.run(self.folder, prompts, live, json.loads), rows)
        self.assertEqual(self.invoke.call_count, 3)
        self.invoke.side_effect = self.fake
        bank.run(self.folder, {"r2-p0-carry": PROMPT}, True, json.loads)
        self.assertEqual(self.invoke.call_count, 4)

    def test_no_replacement_for_timeout_or_stop(self):
        self.record(fake_row(error="timeout"))
        self.record(fake_row("r1-p1-common", error="unexpected_tool"))
        outputs = bank.run(self.folder, {**self.prompts, "r1-p1-common": PROMPT}, True, json.loads)
        self.assertEqual(outputs[SLOT]["error"], "timeout")
        self.assertIsNone(outputs[SLOT]["total_tokens"])
        self.assertEqual(outputs["r1-p1-common"]["total_tokens"], 27)
        self.assertTrue(bank.STOP.intersection(outputs["r1-p1-common"]["problems"]))
        self.assertTrue(all(x["program"] is None for x in outputs.values()))
        self.invoke.assert_not_called()

    def test_stop_codes_survive_projection(self):
        for problem in bank.STOP:
            folder = self.folder / problem
            folder.mkdir()
            if problem == "unexpected_tool":
                row = fake_row(error=problem)
            else:
                row = fake_row()
                row.update(raw=None, error=problem, problems=[problem])
                if problem == "desktop_unavailable":
                    for key in ("exit", "version", "answer_sha256", "response_characters"):
                        del row[key]
                    row.update(dict.fromkeys(delivery.COUNTERS))
                    row.update(events=[], reconnections=0, https_retry=False,
                               turn_completed_seconds=None, completed_by_360s=False)
                elif problem == "model_mismatch":
                    row["actual_model"] = "mismatch"
                elif problem == "model_unavailable":
                    row["model_unavailable"] = True
            self.record(row, folder)
            public = bank.run(folder, self.prompts, True, json.loads)[SLOT]
            self.assertEqual(public["problems"], [problem])
            self.assertEqual(public["error"], problem)
            self.assertIsNone(public["program"])
        self.invoke.assert_not_called()

    def test_reference_time_uses_unrounded_completion(self):
        row = fake_row()
        row.update(seconds=363., finished="2026-01-01T00:06:03+00:00",
                   turn_completed_seconds=360.0000004, completed_by_360s=False)
        row["events"][-1][1] = 360.
        self.record(row)
        self.assertFalse(self.run_wave()["completed_by_360s"])
        self.invoke.assert_not_called()

    def test_duplicate_json_and_partial_response_are_not_retried(self):
        path = self.folder / (SLOT + ".json")
        path.write_bytes(b'{"id":"a","id":"b"}')
        with self.assertRaises(ValueError):
            self.run_wave(True)
        slot = "r2-p0-carry"
        raw = json.dumps({"program": json.dumps(PROGRAM)})
        row = fake_row(slot)
        row.update(raw=raw, response_characters=len(raw), answer_sha256=digest(raw))
        self.record(row)
        with self.assertRaises(ValueError):
            bank.run(self.folder, {slot: PROMPT}, True, json.loads)
        self.invoke.assert_not_called()

    def test_invalid_program_keeps_receipt_without_prose(self):
        self.record(fake_row())

        def reject(value):
            raise ValueError("private rejected text")

        for parse in (reject, lambda _: {"entry": 1, "keep": "private"},
                      lambda _: {"entry": "miss", "keep": "avg"},
                      lambda _: {"entry": 1, "edit": 0},
                      lambda _: {"case": "margin", "edit": "u"},
                      lambda _: {"entry": ["bad", "u"], "keep": 0},
                      lambda _: {"entry": 0, "keep": float("inf")}):
            result = self.run_wave(True, parse)
            self.assertEqual(result["error"], "invalid_program")
            self.assertIsNone(result["program"])
            self.assertNotIn("private", json.dumps(result))
        self.invoke.assert_not_called()

    def test_original_edit_grammar(self):
        program = edits.parse(edits.START)
        self.record(fake_row(program=program))
        self.assertEqual(self.run_wave(parse=edits.parse)["program"], program)

    def test_interrupted_wave_never_fills_gaps(self):
        with self.assertRaises(ValueError):
            self.run_wave()
        self.record(fake_row())
        prompts = {**self.prompts, "r1-p1-common": PROMPT}
        with self.assertRaises(ValueError):
            bank.run(self.folder, prompts, True, json.loads)
        with self.assertRaises(ValueError):
            bank.run(self.folder, {SLOT: "other"}, True, json.loads)
        (self.folder/(SLOT+".pending")).touch()
        with self.assertRaises(ValueError):
            self.run_wave(True)
        self.invoke.assert_not_called()

    def test_exclusive_reservation_survives_interruption(self):
        def interrupt(path, *args, **kwargs):
            path.with_suffix(".pending").touch(exist_ok=False)
            raise OSError("synthetic interruption")

        self.invoke.side_effect = interrupt
        with self.assertRaises(OSError):
            self.run_wave(True)
        with self.assertRaises(ValueError):
            self.run_wave(True)
        self.invoke.assert_called_once()

    def test_validate_all_inputs_before_scheduling(self):
        for prompts in ({}, {**self.prompts, "bad/slot": "test"},
                        {**self.prompts, "second": ""}, {"nul": "test"},
                        {str(i): PROMPT for i in range(4)}):
            with self.assertRaises(ValueError):
                bank.run(self.folder, prompts, True, json.loads)
        self.invoke.assert_not_called()

    def test_tampered_private_rows_are_rejected(self):
        for i, (key, value) in enumerate((
                ("raw", "private altered answer"), ("prompt_sha256", "0"*64),
                ("requested", "unknown"), ("effort", "small"), ("timeout_limit", 360),
                ("total_tokens", 26), ("cached_input_tokens", True), ("started", "private clock"),
                ("events", [["private event", 1]]), ("reconnections", 0), ("https_retry", False),
                ("actual_model", "private model"), ("version", "private version"),
                ("problems", ["private problem"]), ("error", "private reason"),
                ("completed_by_360s", False), ("turn_completed_seconds", 1))):
            folder = self.folder / str(i)
            folder.mkdir()
            row = fake_row()
            row[key] = value
            self.record(row, folder)
            with self.subTest(key=key), self.assertRaises(ValueError):
                bank.run(folder, self.prompts, True, json.loads)
        self.invoke.assert_not_called()


if __name__ == "__main__":
    unittest.main()
