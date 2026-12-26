"""Test phase-specific attribution and inheritance without a provider or real documents."""
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.evidence_lab import run_inheritance as r

p = r.policy
start = p.trial.START
one = dict(seed=dict(gate=-1, carry=50, cuts=[0]*9), axis=[-3]+[0]*10, window=1)
other = dict(seed=dict(gate=6, carry=50, cuts=[0]*9), axis=[1]+[0]*10, window=2)
benefit = Counter({(0, 30, 50): 3})
harm = Counter({(0, -100, -100): 1})
neutral = Counter({(-2, 60, 60): 1})


def respond(row, prompt, fields, evidence):
    if row["id"] == "g4-c1-frozen":
        raise TimeoutError()
    row.update(exit=0, version="test", total_tokens=5, input_tokens=3, output_tokens=2)
    if row["id"] == "g5-c2-state":
        return "{}"
    return json.dumps(dict(program=json.dumps(one), hypothesis="x", rationale="y", falsifier="z"))


class Inheritance(unittest.TestCase):
    def test_phase_rejection_and_withdrawal(self):
        fresh = [benefit, harm, benefit]
        event = p.advance([], one, None, [], fresh)
        self.assertEqual(event["action"], "rollback")
        self.assertEqual(event["costs"], [0, 0, 50, 0, 40])
        self.assertIsNone(event["retained"])
        self.assertEqual(p.stages(event), (start, one["seed"], start))
        a, b = [p.costs(arm, [event], fresh) for arm in ("active", "frozen")]
        self.assertEqual(a["upgrades"], b["upgrades"])
        self.assertEqual(sum(row[6] for row in a["cells"]), 100)
        self.assertEqual(sum(row[6] for row in b["cells"]), 0)
        self.assertEqual(p.costs("state", [event], fresh), {})
        rejected = p.advance([], one, None, [], [harm, benefit, benefit])
        self.assertEqual(rejected["action"], "reject")
        self.assertIsNone(rejected["retained"])
        self.assertEqual(p.costs("active", [rejected], fresh), p.costs("frozen", [rejected], fresh))

    def test_refit_survivor_and_failed_replacement(self):
        first = [benefit, benefit, neutral]
        e = p.advance([], one, None, [], first)
        self.assertEqual(e["retained"], one)
        self.assertEqual(e["after"], one["seed"])
        # Refit before accessing the new block. A negative threshold now covers x=-2.
        f = p.advance([e], None, "failure", first, [harm]*3)
        self.assertEqual(f["calibration"]["step"], 1)
        self.assertEqual(f["before"]["gate"], -4)
        self.assertEqual(f["before"], f["after"])
        self.assertEqual(f["retained"], e["retained"])
        self.assertEqual(p.stages(f), (f["before"],)*3)
        older = p.advance([e], other, None, first, [benefit]*3)
        self.assertEqual(older["before"], f["before"])
        self.assertEqual(older["retained"], one)
        self.assertFalse(p.costs("state", [e], first))
        self.assertNotEqual(p.costs("active", [e], first), p.costs("frozen", [e], first))
        self.assertIn("current_search", p.question(2, 2, "state", [e], first))
        self.assertEqual(p.question(2, 1, "active", [], []), p.question(2, 1, "frozen", [], []))
        with self.assertRaises(ValueError):
            p.question(2, 3, "active", [e], first)
        with self.assertRaises(ValueError):
            p.costs("active", [e], [])
        with self.assertRaises(ValueError):
            p.inherited([e], first+[harm])

    def test_ledger(self):
        data = {c: [benefit, harm, neutral]*5 for c in r.CHAINS}
        slots = [name for g in r.STEPS for _, _, name in r.order(g)]
        with TemporaryDirectory() as tmp, patch.object(r, "design", return_value=({}, data)), \
                patch.object(r, "manifest", return_value=dict(slots=slots)):
            base = Path(tmp)
            ledger = r.collect(base, complete=respond, workers=3)
            self.assertEqual(len(ledger["usage"]), 78)
            self.assertEqual(sum(len(v) for v in ledger["histories"].values()), 120)
            self.assertEqual(ledger["usage"]["g4-c1-frozen"]["error"], "transport_exception")
            self.assertEqual(ledger["usage"]["g5-c2-state"]["error"], "invalid_generator")
            self.assertEqual(r.collect(base), ledger)
            self.assertEqual(ledger["histories"]["1-active"][0], ledger["histories"]["1-frozen"][0])
            with patch.object(r.earlier.old.runner, "invoke", side_effect=AssertionError):
                r.collect(base, complete=respond)
            (base/"calls"/"extra.pending").touch()
            with self.assertRaises(ValueError):
                r.collect(base)

    def test_guard(self):
        cfg = dict(slots=[name for g in r.STEPS for _, _, name in r.order(g)])
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/(cfg["slots"][-1]+".json")).touch()
            with self.assertRaisesRegex(ValueError, "Premature"):
                r.guard(root, cfg)
