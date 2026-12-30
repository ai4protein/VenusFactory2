"""Synthetic receipts and process contracts, without any inference or credentials."""
import json
from pathlib import Path
from types import SimpleNamespace
import unittest

import local_client as c


def turn_result(meter, response, billed=True, seen=False, limit=False):
    obs = c.observed_type(meter)()
    events = [{"type": "thread.started"}, {"type": "turn.started"}]
    if seen:
        events[0].update(model=c.MODEL, reasoning_effort=c.EFFORT)
    if limit:
        events += [dict(type="error", message="HTTP 429 rate limit exceeded")]
    events.append({"type": "item.completed", "item": {"type": "agent_message", "text": response}})
    counts = dict(input_tokens=123, output_tokens=166, cached_input_tokens=5,
                  reasoning_output_tokens=143)
    if billed:
        counts["total_tokens"] = 289
    events.append(dict(type="turn.completed", usage=counts))
    for k, ev in enumerate(events):
        obs.observe(json.dumps(ev).encode(), k)
    job = c.book.Job(0, "shared", 1)
    req = "simulated offer"
    row = dict(id=job.key, prompt=req, prompt_sha256=c.digest(req.encode()),
               timeout_limit=1200, requested=c.MODEL, effort=c.EFFORT, error=None,
               version="codex-cli 0.test", raw=None, exit=0, problems=[], seconds=10.5)
    obs.finalize(row, c.p.FIELDS)
    return row, job, req, "d"*64


class Client(unittest.TestCase):
    def setUp(self):
        self.meter = c.runtime()

    def test_usage(self):
        for seen in (True, False):
            for billed in (True, False):
                result = turn_result(self.meter, json.dumps(c.p.START), billed, seen)
                row = c.project(self.meter, *result)
                self.assertEqual(row["status"], "valid")
                self.assertEqual(row["usage"]["input_tokens"], 123)
                self.assertEqual(row["usage"]["total_tokens"], 289)
                self.assertEqual(row["usage"]["cached_input_tokens"], 5)
                self.assertEqual(row["usage"]["reasoning_output_tokens"], 143)
                self.assertEqual(row["confirmed_effort"], seen)
                self.assertEqual(row["confirmed_model"], seen)
                self.assertEqual(row["source"], "reported" if billed else "summed")
                self.assertNotIn("raw", row)
                self.assertNotIn("prompt", row)

    def test_invalid(self):
        for text, status in (("not json", "failed_delivery"),
                             (json.dumps(c.p.START | {"probe": "1j"}), "invalid_expression"),
                             (json.dumps(c.p.START | {"extra": "1a"}), "failed_delivery")):
            result = turn_result(self.meter, text)
            row = c.project(self.meter, *result)
            self.assertEqual(row["status"], status)
            self.assertIsNone(row["rule"])
            self.assertNotIn("rejected_final", row)
            self.assertEqual(row["usage"]["total_tokens"], 289)
            if status == "failed_delivery":
                self.assertEqual(result[0]["rejected_final"], text)

    def test_refusal_and_reconnect(self):
        result = turn_result(self.meter, json.dumps(c.p.START), limit=True)
        record = c.project(self.meter, *result)
        self.assertIn("explicit_limit", record["issues"])
        self.assertEqual(record["status"], "failed_delivery")
        self.assertTrue(c.TERMINAL.intersection(record["issues"]))

    def test_tamper(self):
        for field, value in (("raw", "different"), ("total_tokens", 401),
                             ("id", "other"), ("effort", "reduced")):
            result = turn_result(self.meter, json.dumps(c.p.START))
            result[0][field] = value
            with self.assertRaises(ValueError):
                c.project(self.meter, *result)

    def test_exact_process(self):
        script = ["codex"] + list(c.COMMAND)
        self.assertTrue(c.exact(tuple(script), script))
        self.assertTrue(c.exact(c.subprocess.list2cmdline(script), script))
        self.assertFalse(c.exact(["cmd", *script], script))
        self.assertFalse(c.exact(["codex", "exec"], script))
        gate = SimpleNamespace(exe="fake", tmp=Path.cwd(), env={})
        for args in (["fake", "exec", "unrelated"], ["fake", "network"]):
            with self.assertRaises(PermissionError):
                c.Gate.process(gate, "fake", args, str(Path.cwd()/"child"), {})
        with self.assertRaises(PermissionError):
            c.Gate.process(gate, "fake", ["fake", "--version"], str(Path.cwd()/"child"),
                           {"OTHER": "extra"})


if __name__ == "__main__":
    unittest.main()
