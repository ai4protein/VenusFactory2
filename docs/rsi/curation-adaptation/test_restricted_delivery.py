"""Exercise the stricter client with byte streams and no executable calls."""
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

import client_review as c
import restricted_delivery as r
from index_inputs import pack

h = c.h


class Stream:
    def __init__(self, injected):
        first = [dict(type="thread.started"), dict(type="turn.started")]
        message = dict(type="item.completed", item=dict(type="agent_message",
                       text=json.dumps(h.w.p.INITIAL.export())))
        close = dict(type="turn.completed", usage=dict(input_tokens=64, output_tokens=55,
                     reasoning_output_tokens=11, cached_input_tokens=9))
        self.stdout = BytesIO(b"".join(map(pack, (*first, *injected, message, close))))
        self.stderr = BytesIO()
        self.stdin = BytesIO()

    def wait(self, timeout):
        if not 0 < timeout <= 1200:
            raise ValueError("unexpected timeout")
        return 0

    def poll(self):
        return 0


def fiction(injected):
    records = []
    request = "A fabricated input for testing the transport."
    job = h.w.Job(6, "shared", 1)
    runtime = h.client.runtime()
    proxy = r.monitor(runtime, lambda *x: records.append(x))
    proxy.delivery._Turn = h.client.observed_type(proxy)
    exe = str(Path(sys.executable).resolve())
    probe = h.client.a.read(h.PROBE)
    with TemporaryDirectory() as tmp, patch.dict(os.environ, {"CODEX_APP_RUNTIME_CLI_PATH": exe}):
        folder = Path(tmp).resolve()
        gate = r.RestrictedGate(runtime)
        gate.started.update(f"index25-{i:02}-shared-1" for i in range(6))
        gate.start_batch([job.key, "unused-1", "unused-2"])

        def version(args, **kw):
            gate.process(exe, args, kw["cwd"], kw["env"])
            return probe["cli"].encode()

        def process(args, **kw):
            gate.process(exe, args, kw["cwd"], kw["env"])
            return Stream(injected)

        with patch.object(h, "location", return_value=folder), \
                patch.object(r.subprocess, "check_output", side_effect=version) as see, \
                patch.object(r.subprocess, "Popen", side_effect=process) as call:
            gate.issue(proxy, (job, request))
            see.assert_called_once()
            call.assert_called_once()
            if gate.turns != 1:
                raise ValueError("wrong number of author turns")
            item = json.loads(h.destination(job).read_bytes())
            check = h.recover(runtime, (job, request), c.PLAN)
            h.validate(check, job, request, c.PLAN)
            if c.check_events(item, True) != [list(x[1:]) for x in records]:
                raise ValueError("rejected event trace")
            return check, records


class Limit(unittest.TestCase):
    def test_command(self):
        trace = h.client.a.read(h.HERE / "client_features.json")
        self.assertEqual(trace["arguments"], list(r.COMMAND))
        self.assertEqual(trace["model_calls"], 0)
        self.assertTrue(trace["help_check"] and trace["feature_check"])
        self.assertEqual(r.COMMAND[:-len(r.RESTRICTIONS)-1], h.client.COMMAND[:-1])
        self.assertEqual(r.COMMAND[-1], "-")
        self.assertIn("--no-read-memories", r.COMMAND)
        self.assertIn("--no-subagents", r.COMMAND)
        self.assertEqual(r.COMMAND[r.COMMAND.index("--web-search") + 1], "disabled")
        self.assertEqual(r.COMMAND[r.COMMAND.index("--sandbox") + 1], "read-only")
        self.assertEqual(len(trace["disabled"]), 12)
        for i, val in enumerate(r.COMMAND):
            if val == "--disable":
                self.assertIn(r.COMMAND[i + 1], trace["disabled"])

    def test_disallow_previous_or_edited_invocation(self):
        args = ["client", *r.COMMAND]
        self.assertTrue(r.allowed("client", args))
        self.assertTrue(r.allowed("client", subprocess.list2cmdline(args)))
        self.assertFalse(r.allowed("client", ["client", *h.client.COMMAND]))
        for i in range(len(args)):
            damaged = args.copy()
            damaged[i] += "X"
            self.assertFalse(r.allowed("client", damaged))
            self.assertFalse(r.allowed("client", subprocess.list2cmdline(damaged)))
        self.assertFalse(r.allowed("client", [*args, "extra"]))

    def test_valid(self):
        row, notes = fiction([])
        self.assertEqual(row["usage"]["total_tokens"], 119)
        self.assertEqual(row["status"], "valid")
        self.assertEqual(row["rule"], h.w.p.INITIAL.export())
        self.assertFalse(notes)
        self.assertFalse(h.cutoff([row]))

    def test_rejection(self):
        items = [dict(type="item.completed", item=dict(type="tool_call", name="functions.update_plan",
                      status="completed", result="not retained"))]
        row, notes = fiction(items)
        self.assertEqual(row["status"], "failed_delivery")
        self.assertIsNone(row["rule"])
        self.assertEqual(row["issues"], ["unexpected_tool"])
        self.assertTrue(h.cutoff([row]))
        self.assertEqual(row["usage"]["total_tokens"], 119)
        self.assertEqual(notes[0][2:], ("item.completed", "tool_call", "update_plan", "completed"))
        self.assertNotIn("not retained", str(notes))

    def test_unknown_items(self):
        record, notes = fiction([dict(type="item.started", item=dict(type="unclassified_type",
                                  name="other", arguments="discard this", status="unspecified text"))])
        self.assertTrue(h.cutoff([record]))
        self.assertEqual(notes[0][2:], ("item.started", "unclassified", "unspecified", "unspecified"))
        self.assertFalse(record["rule"])
        self.assertNotIn("discard this", str(notes))

    def test_access_events(self):
        for clue, label in (("429", "explicit_limit"), ("403", "explicit_denial")):
            record, _ = fiction([dict(type="turn.failed", message=clue)])
            self.assertIsNone(record["rule"])
            self.assertTrue(h.cutoff([record]))
            self.assertIn(label, record["issues"])

    def test_provenance_required(self):
        untouched = dict(events=[], problems=[])
        self.assertEqual(c.check_events(untouched, False), [])
        changed = dict(untouched, client_arguments=r.STAMP)
        self.assertEqual(c.check_events(changed, True), [])
        with self.assertRaises(ValueError):
            c.check_events(changed, False)
        with self.assertRaises(ValueError):
            c.check_events(dict(changed, client_arguments=c.PLAN), True)
        with self.assertRaises(ValueError):
            c.check_events(dict(changed, problems=["unexpected_tool"]), True)
        with self.assertRaises(ValueError):
            c.first_six([{}] * 6, [{}] * 4)


if __name__ == "__main__":
    unittest.main()
