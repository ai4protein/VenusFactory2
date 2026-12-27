"""Purely synthetic CLI streams. No executable or model provider is invoked."""
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import delivery as d


FIELDS = ("hypothesis", "rationale", "falsifier", "program")
ANSWER = json.dumps(dict.fromkeys(FIELDS, "sample"))
USAGE = dict(input_tokens=120, output_tokens=82,
             input_tokens_details={"cached_tokens": 60},
             output_tokens_details={"reasoning_tokens": 76})
START = {"type": "turn.started"}
END = {"type": "turn.completed", "usage": USAGE}


def answer(raw=ANSWER):
    return {"type": "item.completed", "item": {"type": "agent_message", "text": raw}}


def encode(items):
    return b"".join((item if type(item) is bytes else json.dumps(item).encode()) + b"\n"
                    for item in items)


class FakeProcess:
    """Mock the three OS pipes and the parent-side process lifecycle."""
    def __init__(self, events, stderr=b"", *, exit_code=0, expired=False):
        self.stdout = io.BytesIO(encode(events))
        self.stderr = io.BytesIO(stderr)
        self.stdin = io.BytesIO()
        self.exit_code = exit_code
        self.expired = expired
        self.result = None
        self.kills = 0

    def wait(self, timeout):
        if self.result is None:
            if self.expired:
                raise subprocess.TimeoutExpired("mock", timeout)
            self.result = self.exit_code
        return self.result

    def kill(self):
        self.kills += 1
        self.result = -9

    def poll(self):
        return self.result


class Delivery(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "slot.json"
        self.pending = self.path.with_suffix(".pending")
        self.exe = str(self.root / "fake-codex.exe")
        Path(self.exe).touch()
        self.version = self.mock(patch.object(d.subprocess, "check_output",
                                             return_value=b"codex-cli 1.2.3-alpha.1\n"))
        self.spawn = self.mock(patch.object(d.subprocess, "Popen"))
        self.mock(patch.dict(d.os.environ, {"CODEX_APP_RUNTIME_CLI_PATH": self.exe,
                                            "VENUSFACTORY_RUNTIME_MODE": "local",
                                            "WEBUI_V2_MODE": "local",
                                            "SYNTHETIC_BEARER": "redact-this"}))

    def mock(self, obj):
        result = obj.start()
        self.addCleanup(obj.stop)
        return result

    def receive(self, **kwargs):
        row = d.invoke(self.path, "slot", "anonymous numbers", FIELDS, **kwargs)
        self.assertEqual(json.loads(self.path.read_bytes()), row)
        self.assertFalse(self.pending.exists())
        self.assertNotIn("redact-this", self.path.read_text(encoding="utf8"))
        self.assertIsNone(row["cost_usd"])
        self.assertEqual((row["requested"], row["effort"]), ("gpt-6.3-astra", "ultra"))
        return row

    def test_local_profile_schema_and_sanitized_telemetry(self):
        events = [
            {"type": "thread.started", "thread_id": "redact-this"},
            dict(START, turn={"model": d.MODEL, "reasoning_effort": "ultra"}),
            {"type": "error", "message": "Reconnecting... 1/4 redact-this"},
            {"type": "item.completed", "item": {"type": "error", "severity": "warning",
             "message": "Falling back from WebSockets to HTTPS redact-this"}},
            {"type": "item.completed", "item": {"type": "reasoning", "text": "redact-this"}},
            answer(), END]
        process = FakeProcess(events, b"redact-this\n")
        seen = []

        def fake(cmd, **opts):
            cwd = Path(opts["cwd"])
            seen.append((cwd, json.loads((cwd/"schema.json").read_bytes()), self.pending.exists()))
            return process

        self.spawn.side_effect = fake
        row = self.receive()
        self.spawn.assert_called_once()
        self.version.assert_called_once()
        cmd = self.spawn.call_args.args[0]
        self.assertEqual(cmd[:4], [self.exe, "exec", "--model", d.MODEL])
        self.assertEqual(cmd[cmd.index("-c")+1], 'model_reasoning_effort="ultra"')
        self.assertEqual([cmd[i+1] for i, v in enumerate(cmd) if v == "--disable"],
                         ["shell_tool", "multi_agent"])
        self.assertEqual(cmd[cmd.index("--sandbox")+1], "read-only")
        self.assertIn("--ephemeral", cmd)
        self.assertIn("--ignore-user-config", cmd)
        self.assertEqual(cmd[-1], "-")
        self.assertNotIn("anonymous numbers", " ".join(cmd))
        opts = self.spawn.call_args.kwargs
        self.assertNotIn("SYNTHETIC_BEARER", opts["env"])
        self.assertFalse(opts.get("shell"))
        cwd, schema, reserved = seen[0]
        self.assertTrue(reserved)
        self.assertFalse(cwd.exists())
        self.assertEqual(schema["required"], list(FIELDS))
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(schema["properties"], {k: {"type": "string"} for k in FIELDS})
        self.assertIsNone(row["error"])
        self.assertEqual(row["raw"], ANSWER)
        self.assertEqual(row["answer_sha256"], sha256(ANSWER.encode()).hexdigest())
        self.assertEqual(row["actual_model"], d.MODEL)
        self.assertTrue(row["completed_by_360s"])
        self.assertEqual(row["events"][-1][0], "turn.completed")
        self.assertEqual(row["reconnections"], 1)
        self.assertTrue(row["https_retry"])
        self.assertEqual(tuple(row[k] for k in d.COUNTERS), (120, 82, 202, 60, 76))
        self.assertEqual(row["timeout_limit"], 720)

    def test_timeout_keeps_unknowns_and_never_retries(self):
        process = FakeProcess([START, b'{"type":"turn.compl'], expired=True)
        self.spawn.return_value = process
        row = self.receive(timeout=12)
        self.assertEqual((row["error"], row["timeout_limit"]), ("timeout", 12))
        self.assertIsNone(row["raw"])
        self.assertNotIn("exit", row)
        self.assertTrue(all(row[k] is None for k in d.COUNTERS))
        self.assertFalse(row["completed_by_360s"])
        self.assertEqual(process.kills, 1)
        with self.assertRaises(FileExistsError):
            self.receive()
        self.spawn.assert_called_once()

    def test_completion_before_process_timeout_is_not_a_success(self):
        self.spawn.return_value = FakeProcess([START, answer(), END], expired=True)
        row = self.receive()
        self.assertEqual(row["error"], "timeout")
        self.assertIsNone(row["raw"])
        self.assertEqual(row["total_tokens"], 202)
        self.assertTrue(row["completed_by_360s"])
        self.assertIsNone(row["actual_model"])

    def test_reservation_blocks_interrupted_request(self):
        self.pending.write_bytes(b"retained")
        with self.assertRaises(FileExistsError):
            self.receive()
        self.assertEqual(self.pending.read_bytes(), b"retained")
        self.assertFalse(self.path.exists())
        self.spawn.assert_not_called()
        self.version.assert_not_called()

    def test_transport_failure_and_environment_guards(self):
        self.spawn.side_effect = OSError("redact-this")
        row = self.receive()
        self.assertEqual(row["error"], "transport_exception")
        self.assertEqual(row["exception_type"], "OSError")
        self.path = self.root / "remote.json"
        with patch.dict(d.os.environ, {"WEBUI_V2_MODE": "online"}):
            self.assertEqual(self.receive()["error"], "desktop_unavailable")
        self.path = self.root / "invalid.json"
        self.version.return_value = b"unexpected version redact-this"
        self.assertEqual(self.receive()["error"], "invalid_cli_version")
        self.spawn.assert_called_once()

    def test_unavailable_on_stderr_and_no_recovery_call(self):
        self.spawn.return_value = FakeProcess([START], b"model_not_found redact-this", exit_code=1)
        row = self.receive()
        self.assertTrue(row["model_unavailable"])
        self.assertEqual(row["error"], "model_unavailable")
        self.assertIn("cli_failed", row["problems"])
        self.spawn.assert_called_once()

    def test_invalid_configuration_never_dispatches(self):
        for fields in ((), ["x"], ("x", "x"), (None,), ("",)):
            with self.assertRaises(ValueError):
                d.invoke(self.path, "slot", "prompt", fields)
        for timeout in (-1, float("nan"), False, 0):
            with self.assertRaises(ValueError):
                d.invoke(self.path, "slot", "prompt", FIELDS, timeout=timeout)
        self.spawn.assert_not_called()
        self.assertFalse(self.pending.exists())


class Decoder(unittest.TestCase):
    def decode(self, events, *, end=0.5, exit_code=0):
        stream = d._Turn()
        for line in encode(events).splitlines():
            stream.observe(line, end)
        row = {"exit": exit_code, "raw": None, "error": None}
        stream.finalize(row, FIELDS)
        return row

    def test_wall_time_boundary_and_absent_counters(self):
        for seconds, before in ((359.99, True), (360, True), (360.000001, False)):
            row = self.decode([START, answer(), {"type": "turn.completed"}], end=seconds)
            self.assertEqual(row["turn_completed_seconds"], seconds)
            self.assertEqual(row["completed_by_360s"], before)
            self.assertTrue(all(row[k] is None for k in d.COUNTERS))
            self.assertIsNone(row["actual_model"])
            self.assertEqual(row["raw"], ANSWER)

    def test_reject_ambiguous_failed_tool_or_model_events(self):
        for events, expected in (
            ([START, answer(), END, END], "invalid_completion"),
            ([START, answer(), answer(), END], "unexpected_message"),
            ([START, END], "invalid_completion"),
            ([answer(), END], "missing_start"),
            ([START, START, answer(), END], "duplicate_turn"),
            ([START, answer()], "missing_completion"),
            ([START, {"type": "response.failed"}, answer(), END], "turn_failed"),
            ([START, {"type": "turn.failed", "error": "model_not_supported"}], "model_unavailable"),
            ([START, {"type": "item.started", "item": {"type": "command_execution"}},
              answer(), END], "unexpected_tool"),
            ([dict(START, model=d.MODEL), answer(), dict(END, response={"model": "other"})],
             "model_mismatch"),
            ([dict(START, turn={"reasoning_effort": "low"}), answer(), END], "effort_mismatch"),
            ([START, b"malformed", answer(), END], "invalid_event"),
            ([START, {"type": "unrecognized"}, answer(), END], "invalid_event"),
        ):
            with self.subTest(expected=expected):
                row = self.decode(events)
                self.assertIn(expected, row["problems"])
                self.assertIsNone(row["raw"])
        row = self.decode([START, answer(), END, END])
        self.assertTrue(all(row[k] is None for k in d.COUNTERS))
        self.assertFalse(row["completed_by_360s"])
        self.assertEqual(self.decode([START, answer(), END], exit_code=1)["error"], "cli_failed")

    def test_strict_string_schema_duplicates_and_exact_size(self):
        for raw in (ANSWER.replace("sample", "", 1), ANSWER.replace('"sample"', "2", 1),
                    ANSWER.replace("{", '{"program":"duplicated",', 1), "[]", '{"only":"x"}',
                    ANSWER.replace("{", '{"other":"x",', 1), "not JSON"):
            row = self.decode([START, answer(raw), END])
            self.assertEqual(row["error"], "invalid_response")
            self.assertIsNone(row["raw"])
        allowed = ANSWER.ljust(8000)
        self.assertEqual(self.decode([START, answer(allowed), END])["raw"], allowed)
        self.assertEqual(self.decode([START, answer(allowed+" "), END])["error"],
                         "oversize_response")

    def test_counter_aliases_details_and_failure_detection(self):
        legacy = dict(prompt_tokens=8, completion_tokens=3, total_tokens=11,
                      prompt_tokens_details={"cached_tokens": 0},
                      completion_tokens_details={"reasoning_tokens": 3})
        valid = self.decode([START, answer(), dict(END, usage=legacy)])
        self.assertEqual(tuple(valid[k] for k in d.COUNTERS), (8, 3, 11, 0, 3))
        for patch_values in ({"input_tokens": 7}, {"total_tokens": 10}, {"cached_input_tokens": 12},
                             {"reasoning_output_tokens": 6}, {"prompt_tokens": False},
                             {"completion_tokens": -1}, {"completion_tokens": 2**63}):
            row = self.decode([START, answer(), dict(END, usage={**legacy, **patch_values})])
            self.assertEqual(row["error"], "invalid_usage")
            self.assertTrue(all(row[k] is None for k in d.COUNTERS))
