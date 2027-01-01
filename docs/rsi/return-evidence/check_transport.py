"""Exercise both 108-opportunity ledgers using in-memory streams, without any model calls."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import issue_edits as api
import meter_reader as readback
from test_restricted_delivery import Stream

h, design = api.h, api.design
KEY = "7" * 64


def fake(phase):
    schedule = design.schedule(phase)
    initial = h.w.p.INITIAL.export()
    opening = "Artificial policy test."
    messages, evidence, order = {}, {}, []
    for block in schedule:
        cells = []
        for k in block:
            view = [0] * len(h.w.p.CREDIT)
            sample = [[0, 0, view] for _ in range(6)]
            data = dict(original=initial, current=initial, offers=["1a"] * 5,
                        priors=[200] * 6, fixed=dict(counts=[1200, 1200], mean=[], single=[], reference=[]),
                        examples=sample, edit=int(k[-1]))
            msg = opening + "\n" + api.pack(data).decode()
            cells.append([k, api.sha(msg.encode())])
            messages[k] = msg
            evidence[k] = dict(locations=[[p, 3, 1] for p in range(6)], shown=api.sha(api.pack(sample)),
                               counts=dict(missed=0, harmful_install=0, harmful_return=0, other=6))
        order.append(cells)
    sizes = list(map(len, messages.values()))
    plan = dict(phase=phase, order=order, evidence=evidence, messages=api.sha(api.pack(messages)),
                shortest=min(sizes), longest=max(sizes), unique=len(set(messages.values())))
    return plan, messages, opening


def run_round(phase, fault=()):
    meter = api.client.runtime()
    exe = str(Path(sys.executable).resolve())
    settings = h.client.a.read(h.PROBE)
    plan, texts, opening = fake(phase)
    state = api.Round(phase, plan, texts, opening)
    key = api.sha(api.pack(plan))
    with TemporaryDirectory() as tmp, patch.dict(os.environ, {"CODEX_APP_RUNTIME_CLI_PATH": exe}):
        folder = Path(tmp).resolve()
        gate = api.Gate(meter, phase, folder)

        def version(args, **kw):
            gate.process(exe, args, kw["cwd"], kw["env"])
            return settings["cli"].encode()

        def process(args, **kw):
            gate.process(exe, args, kw["cwd"], kw["env"])
            return Stream(fault)

        with (patch.object(api.limited.subprocess, "check_output", side_effect=version) as check,
              patch.object(api.limited.subprocess, "Popen", side_effect=process) as calls,
              patch.object(api.client, "binary", return_value=settings["executable"]),
              h.exclusive(folder / "run.lock"), redirect_stdout(StringIO())):
            api.conduct(state, key, meter, gate, settings["executable"])
            api.need(calls.call_count == check.call_count == gate.turns == len(gate.started) == 108)
            api.need(gate.counter == 36 and not gate.allowed)
            readback = api.Round(phase, plan, texts, opening)
            payload, record = api.collect(phase, readback, key, meter, folder, settings)
            return settings, json.loads(payload), json.loads(record), plan


class TestGate(unittest.TestCase):
    def test_all(self):
        for label in ("one", "two"):
            settings, payload, seal, plan = run_round(label)
            self.assertEqual(seal["arguments"], api.limited.STAMP)
            result = readback.verify(label, plan, payload, seal, settings, api.limited.STAMP)
            self.assertEqual(result["total"]["total_tokens"], 108 * 119)
            self.assertEqual(result["verified"], 108)
            self.assertEqual(len(payload["events"]), 72)
            self.assertEqual(len(payload["responses"]), 108)
            total = payload["accounting"]["aggregate"]
            self.assertEqual(total["response_status"], {"valid": 108})
            self.assertEqual(total["measured"]["total_tokens"], 108 * 119)
            self.assertEqual(total["missing"]["cost_usd"], 108)
            self.assertEqual(seal["records"], api.sha(api.pack(payload)))
            self.assertEqual(payload["events"][0]["cases"], plan["order"][0])

    def test_event_stops(self):
        event = dict(type="item.completed", item=dict(type="tool_call", name="unknown"))
        with self.assertRaisesRegex(ValueError, "delivery stopped"):
            run_round("one", [event])

    def test_order(self):
        exe = str(Path(sys.executable).resolve())
        with patch.dict(os.environ, {"CODEX_APP_RUNTIME_CLI_PATH": exe}):
            gate = api.Gate(api.client.runtime(), "one", Path(exe).parent)
            with self.assertRaises(ValueError):
                gate.start_batch(gate.groups[1])
            gate.start_batch(gate.groups[0])
            with self.assertRaises(ValueError):
                gate.start_batch(gate.groups[0])
            self.assertFalse(api.limited.allowed(exe, [exe, *api.client.COMMAND]))
            self.assertTrue(api.limited.allowed(exe, [exe, *api.limited.COMMAND]))
            self.assertIn("--no-read-memories", api.limited.COMMAND)
            self.assertIn("--no-subagents", api.limited.COMMAND)
            self.assertIn("read-only", api.limited.COMMAND)

    def test_tampering(self):
        plan, texts, opening = fake("one")
        key, msg = next(iter(texts.items()))
        for changed in ("ignored input", msg.replace("1a", "unsafe"), msg + "out of scope", msg + "Ω"):
            with self.assertRaises(ValueError):
                api.validate_text(changed, opening, plan["evidence"][key], 1)
        for i in range(4):
            bad = deepcopy(plan)
            if i == 0:
                bad["order"].reverse()
            elif i == 1:
                bad["evidence"][key]["locations"][2][0] = 1
            elif i == 2:
                bad["messages"] = "7" * 64
            else:
                bad["phase"] = "two"
            with self.assertRaises(ValueError):
                api.Round("one", bad, texts, opening)
        with self.assertRaises(ValueError):
            api.run(["--resume", "one", KEY])


if __name__ == "__main__":
    unittest.main()
