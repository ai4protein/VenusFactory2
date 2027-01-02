"""Exercise the same blocked, fail-closed request path without any model access."""
from copy import deepcopy
from datetime import datetime,timezone
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from source import AREA
from study_runtime import editions as e
from editions import sha,pack
import issue as d
import balance as sim
import usage as consumption
import alert_protocol as plan


class Client(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.args = sim.first()
        cls.bundle = sim.simulate(1,*cls.args)

    def test_imports(self):
        for names in ("issue, trial_packs","trial_packs, issue"):
            code = (f"import {names}, editions as e, pathlib; "
                    "assert pathlib.Path(trial_packs.baselines.__file__).resolve()==pathlib.Path('baselines.py').resolve(); "
                    "assert issue.client.runtime().delivery.MODEL=='gpt-6.3-astra'; "
                    "assert e.ROOT.is_relative_to(issue.client.a.BASE)")
            subprocess.run([sys.executable,"-B","-S","-c",code],cwd=AREA,check=True,timeout=60)

    def test_policy(self):
        exe = str(Path(sys.executable).resolve())
        with patch.dict(os.environ,{"CODEX_APP_RUNTIME_CLI_PATH":exe}):
            gate = d.Gate(d.client.runtime(),4,Path(exe).parent)
            self.assertEqual(len(gate.groups),12)
            self.assertRaises(ValueError,gate.start_batch,gate.groups[1])
            gate.start_batch(gate.groups[0])
            self.assertRaises(ValueError,gate.start_batch,gate.groups[0])
            self.assertTrue(d.limited.allowed(exe,[exe,*d.limited.COMMAND]))
            self.assertFalse(d.limited.allowed(exe,[exe,*d.client.COMMAND]))
            for part in ("--no-subagents","--no-read-memories","read-only","--ephemeral","--web-search"):
                self.assertIn(part,d.limited.COMMAND)

    def test_interruption(self):
        fault = dict(type="item.completed",item=dict(type="tool_call",name="unrecognized"))
        with self.assertRaisesRegex(ValueError,"delivery stopped"):
            sim.simulate(1,*self.args,faults=[fault])
        self.assertRaises(ValueError,d.run,["--retry","1","0"*64])

    def test_irreversible(self):
        with TemporaryDirectory() as folder:
            safe = Path(folder).resolve()
            with patch.dict(os.environ, {"VF2_ALERT_CACHE": str(safe)}), patch.object(plan, "AREA", safe):
                plan.clear(1)
                plan.root(1).mkdir()
                self.assertRaises(ValueError, plan.clear, 1)
                plan.clear(2)
                e.put(plan.messages(3), b"{}\n")
                self.assertRaises(ValueError, plan.clear, 2)
                self.assertRaises(FileExistsError, e.put, plan.messages(3), b"{}\n")

    def test_receipts(self):
        result = consumption.reconcile(1,*self.bundle)
        self.assertEqual(result["status"],dict(valid=8,invalid_expression=1))
        self.assertEqual(result["tokens"],9*283)
        stats = self.bundle[1]["charges"]["all"]
        self.assertEqual(stats["missing"]["total_tokens"],0)
        self.assertEqual(stats["missing"]["cost_usd"],9)

    def test_message_changes(self):
        for fault in range(5):
            spec,messages,prefix,rows = deepcopy(self.args)
            if fault == 0:
                spec["order"].reverse()
            elif fault == 1:
                spec["calibration"] = "0"*64
            elif fault == 2:
                spec["shortest"] -= 1
            elif fault == 3:
                spec["details"][next(iter(messages))]["history"] = "2"*64
            else:
                for batch in spec["order"]:
                    for item in batch:
                        k = item[0]
                        messages[k] = messages[k].replace('"generation":1','"generation":2')
                        item[1] = sha(messages[k].encode())
                spec["messages"] = sha(pack(messages))
            with self.subTest(fault=fault):
                self.assertRaises(ValueError,d.Round,1,spec,messages,prefix,rows)

    def test_mismeasurement(self):
        for fault in range(9):
            spec,raw,proof,settings,stamp = deepcopy(self.bundle)
            events = raw["events"]
            first = raw["responses"][0]
            if fault == 0:
                first["usage"]["total_tokens"] += 1
            elif fault == 1:
                raw["charges"]["all"]["measured"]["input_tokens"] += 1
            elif fault == 2:
                first["receipt"] = raw["responses"][2]["receipt"]
            elif fault == 3:
                events[0]["cases"][0][0] = "other"
            elif fault == 4:
                first["rule"] = raw["responses"][1]["rule"]
            elif fault == 5:
                first["version"] = "other"
            elif fault == 6:
                events[1]["started"].pop()
            elif fault == 7:
                raw["responses"][1]["rule"]["rank"] = "1w"
            else:
                events[1]["utc"] = "2000-01-01T00:00:00+00:00"
            events[1]["responses"] = [sha(pack(r)) for r in raw["responses"][:3]]
            proof.update(ledger=sha(b"".join(map(pack,events))),records=sha(pack(raw)))
            with self.subTest(fault=fault):
                self.assertRaises(ValueError,consumption.reconcile,1,spec,raw,proof,settings,stamp)

    def test_cutoff(self):
        self.assertRaises(ValueError,consumption.reconcile,1,*self.bundle,
                          after=datetime.max.replace(tzinfo=timezone.utc))
        self.assertRaises(ValueError,consumption.reconcile,2,*self.bundle)
        rows = deepcopy(self.bundle[1]["responses"][:3])
        rows[1]["usage"]["total_tokens"] = None
        with self.assertRaisesRegex(ValueError,"delivery stopped"):
            d.complete(rows)
