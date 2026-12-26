"""Use only synthetic archives and an in-memory replacement for model calls."""
from collections import Counter
from contextlib import ExitStack, redirect_stdout
from datetime import datetime, timedelta, timezone
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.evidence_lab import check_inheritance_ledger as verifier


def sample(i, expert=False):
    n = 20 if expert else 200
    items = []
    for j in range(n):
        ranks = [n-j, j+1, (i+j+1) % n+1, (i-j) % n+1, (n-j+5*i) % n+1]
        if expert:
            grade = ((j+3*i) % 7) % 3
            credit = [5000*grade, 10000*int(grade == 2)]
        else:
            index = (j+7*i) % n if i % 4 == 0 else j
            credit = [index+1 if index < 10 else 0]
        items.append([*ranks, *credit])
    return dict(topic=str(i), family=f"f{i}", items=items)


def offline(row, prompt, fields, evidence):
    if row["id"] == "g1-c3-shared":
        raise TimeoutError("Synthetic timeout")
    row.update(input_tokens=35, output_tokens=18, total_tokens=53, reasoning_output_tokens=4,
               cached_input_tokens=12, exit=0, version="fixture", cost_usd=.125)
    if row["id"] == "g2-c4-frozen":
        return "{}"
    if row["id"] == "g4-c5-state":
        return "x"*8001
    x = int(verifier.audit.digest(prompt)[-4:], 16)
    seed = dict(gate=x%211-103, carry=x%101, cuts=[(x+i)%97-41 for i in range(9)])
    p = dict(seed=seed, axis=[x%51, 7, *[i-5 for i in range(9)]], window=1+x%4)
    return json.dumps(dict(hypothesis="one", rationale="two", falsifier="three", program=json.dumps(p)))


def archive(root):
    from scripts.evidence_lab import run_inheritance as driver

    memory = root/"docs/rsi/decision-memory"
    memory.mkdir(parents=True)
    for name in verifier.INPUTS:
        path = root/name
        if path.suffix != ".json":
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("fixture\n", encoding="utf8")
    history = [sample(i) for i in range(570)]
    panel = driver.earlier.old.panel
    design = panel.train_design(panel.Panel(history, source="historical"), driver.CHAINS)
    for name, obj in (("dispatch", dict(design=design)), ("development", dict(rows=history)),
                      ("transfer", dict(rows=[sample(i, True) for i in range(151)]))):
        (memory/(name+".json")).write_text(json.dumps(obj), encoding="utf8")
    with ExitStack() as stack, redirect_stdout(StringIO()):
        stack.enter_context(patch.object(driver, "ROOT", root))
        for module, path in (
                (driver, "scripts/evidence_lab/run_inheritance.py"),
                (driver.earlier, "scripts/evidence_lab/run_trial_learning.py"),
                (driver.policy, "src/agent/scientist/evidence_lab/generator_inheritance.py"),
                (driver.policy.trial, "src/agent/scientist/evidence_lab/trial_learning.py"),
                (driver.policy.trial.rules, "src/agent/scientist/evidence_lab/feedback_attribution.py"),
                (driver.earlier.old.runner.desktop, "src/agent/scientist/literature_fallback/desktop.py")):
            stack.enter_context(patch.object(module, "__file__", str(root/path)))
        driver.collect(root/verifier.STUDY, complete=offline, workers=2)


class InheritanceLedger(unittest.TestCase):
    def test_period_specific_cost_attribution(self):
        parent = verifier.trial.INITIAL
        proposal = dict(gate=-1, carry=50, cuts=[99]*9)
        event = dict(before=parent, during=proposal, after=parent, generator=None, proposal=proposal,
                     gains=[1, -9, 7], action="rollback", costs=[0, 0, 9, 0, 7], error=None)
        blocks = [Counter({(0, 4, 6): n}) for n in (1, 2, 3)]
        observed = verifier.context_history("active", [event], blocks)
        fixed = verifier.context_history("frozen", [event], blocks)
        self.assertEqual(observed["cells"][5], [6, 0, 24, 36, 16, 24, 0, 0, 12])
        self.assertEqual(fixed["cells"][5], [6, 0, 24, 36, 24, 36, 0, 0, 0])
        self.assertEqual(observed["upgrades"], fixed["upgrades"])
        self.assertEqual(verifier.context_history("state", [event], blocks), {})
        accepted = dict(event, after=proposal, action="accept")
        applied = verifier.context_history("active", [accepted], blocks)
        self.assertEqual(applied["cells"][5][-5:], [4, 6, 0, 0, 30])
        failed = dict(error="timeout", before=parent, after=parent)
        retry = verifier.context_history("active", [failed], blocks)
        self.assertEqual(retry["cells"], fixed["cells"])
        self.assertEqual(retry["upgrades"], [dict(failed=True)])
        with self.assertRaises(ValueError):
            verifier.context_history("active", [failed], blocks[:2])

    def test_recalibrated_generator_and_failed_inheritance(self):
        seed = verifier.trial.INITIAL
        program = dict(seed=seed, axis=[1]+[0]*10, window=1)
        retained = dict(retained=program, after=seed)
        fresh = [Counter({(0, 20, 40): 1})]*3
        inherited, parent, fit = verifier.incumbent([retained], fresh)
        self.assertEqual(inherited, program)
        self.assertEqual((parent["gate"], fit["step"]), (-1, -1))
        self.assertEqual(verifier.incumbent([retained], fresh, True), (None, seed, None))
        with self.assertRaises(ValueError):
            verifier.incumbent([retained], fresh[:2])
        counts = {c: fresh*5 for c in verifier.audit.CHAIN}
        records = {slot: {} for _, _, _, slot in verifier.schedule()}

        def reply(row, slot, context):
            if slot.startswith("g2"):
                self.assertIsNotNone(context["current_search"])
                if slot.endswith("state"):
                    return None, "timeout"
            return dict(program, seed=dict(seed, gate=-1)), None

        with patch.object(verifier, "receipt", side_effect=reply):
            result = verifier.reconstruct(counts, records)
        events = result["histories"]["1-state"]
        self.assertEqual(events[0]["action"], "accept")
        self.assertEqual(events[1]["error"], "timeout")
        self.assertEqual(events[1]["retained"], events[0]["generator"])
        self.assertEqual(events[2]["inherited"], events[0]["generator"])
        self.assertEqual(events[2]["action"], "rollback")
        self.assertIsNotNone(events[2]["calibration"])

    def test_round_barriers_allow_concurrency(self):
        start = datetime(2025, 1, 1, tzinfo=timezone.utc)
        records = {}
        for _, g, _, slot in verifier.schedule():
            records[slot] = dict(started=(start + timedelta(minutes=g)).isoformat(),
                                 finished=(start + timedelta(minutes=g, seconds=10)).isoformat())
        self.assertEqual(len(records), 78)
        verifier.timing(records)
        row = records["g2-c1-frozen"]
        row["started"] = (start + timedelta(minutes=1, seconds=9)).isoformat()
        with self.assertRaisesRegex(ValueError, "overlap"):
            verifier.timing(records)
        row["started"] = "2025-01-01T00:02:00"
        with self.assertRaisesRegex(ValueError, "interval"):
            verifier.timing(records)

    def test_missing_cost_and_invalid_accounting(self):
        row = dict(input_tokens=5, output_tokens=2, total_tokens=7, cost_usd=None, seconds=2.)
        self.assertEqual(verifier.accounting([row])["cost_usd"], dict(known=None, unknown=1))
        for invalid in (dict(cost_usd=-1), dict(cost_usd=True), dict(seconds=float("inf")),
                        dict(reasoning_output_tokens=3), dict(total_tokens=8)):
            with self.assertRaises(ValueError):
                verifier.accounting([dict(row, **invalid)])

    def test_synthetic_receipts_and_tampering(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            archive(root)
            report = verifier.verify(root)
            self.assertEqual(report["verified_transitions"], 120)
            self.assertEqual(report["totals"]["attempts"], 78)
            self.assertEqual(report["by_arm"]["shared"]["attempts"], 6)
            self.assertEqual(report["by_arm"]["active"]["attempts"], 24)
            self.assertEqual(report["totals"]["total_tokens"], dict(known=77*53, unknown=1))
            self.assertEqual(report["totals"]["cost_usd"], dict(known=77*.125, unknown=1))
            self.assertEqual(report["nominations"], 75)
            self.assertEqual(report["actions"]["failed"], 5)
            self.assertEqual(report["failed_slots"], {"g1-c3-shared": "transport_exception",
                                                      "g2-c4-frozen": "invalid_generator",
                                                      "g4-c5-state": "oversize_response"})
            base = root/verifier.STUDY
            decisions = base/"decisions.json"
            changed = json.loads(decisions.read_bytes())
            changed["histories"]["1-active"][0]["calibration"] = {}
            decisions.write_text(json.dumps(changed), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "calibration"):
                verifier.verify(root)
            target = base/"calls/g2-c1-active.json"
            record = json.loads(target.read_bytes())
            prefix, _, suffix = record["prompt"].rpartition("\n")
            context = json.loads(suffix)
            modified = dict(context, history={})
            record["prompt"] = prefix+"\n"+json.dumps(modified, sort_keys=True, separators=(",", ":"))
            record["prompt_sha256"] = verifier.audit.digest(record["prompt"])
            with self.assertRaisesRegex(ValueError, "Prompt history"):
                verifier.receipt(record, record["id"], context)
            target.write_text(json.dumps(record), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "seal"):
                verifier.verify(root)
            target.with_suffix(".pending").write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "coverage"):
                verifier.verify(root)


if __name__ == "__main__":
    unittest.main()
