from copy import deepcopy
import os
from pathlib import Path
import sys
from unittest import TestCase
from unittest.mock import patch

import access_dispatch as d
import practice_access as sim
from availability import pack, sha


class Issuance(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = sim.fixture(1, [], None, sim.examples())

    def test_order(self):
        exe = str(Path(sys.executable).resolve())
        with patch.dict(os.environ, {"CODEX_APP_RUNTIME_CLI_PATH": exe}):
            gate = d.Gate(d.client.runtime(), 1, Path(exe).parent)
            self.assertEqual(len(gate.groups), 4)
            with self.assertRaises(ValueError):
                gate.start_batch(gate.groups[-1])
            gate.start_batch(gate.groups[0])
            with self.assertRaises(ValueError):
                gate.start_batch(gate.groups[0])
            self.assertFalse(d.limited.allowed(exe, [exe, *d.client.COMMAND]))
            self.assertTrue(d.limited.allowed(exe, [exe, *d.limited.COMMAND]))
            for arg in ("--no-read-memories", "--no-subagents", "read-only", "--ephemeral"):
                self.assertIn(arg, d.limited.COMMAND)

    def test_interruption(self):
        fail = dict(type="item.completed", item=dict(type="tool_call", name="unknown"))
        with self.assertRaisesRegex(ValueError, "delivery stopped"):
            sim.exercise(1, self.first, fault=[fail])
        with self.assertRaises(ValueError):
            d.run(["--repeat", "1", "4"*64])

    def test_tampering(self):
        for i in range(5):
            plan, values, opening, groups, history = deepcopy(self.first)
            key = next(iter(values))
            if i == 0:
                plan["order"].reverse()
            elif i == 1:
                plan["details"][key]["path"] = "0"*64
            elif i == 2:
                groups["fit"] += 1
            elif i == 3:
                plan["calibration"] = "0"*64
            else:
                for row in plan["order"]:
                    for rec in row:
                        label = rec[0]
                        text = values[label].replace('"generation":1', '"generation":2')
                        values[label] = text
                        rec[1] = sha(text.encode())
                plan["messages"] = sha(pack(values))
            with self.subTest(i=i), self.assertRaises(ValueError):
                d.Round(1, plan, values, opening, groups, history)
