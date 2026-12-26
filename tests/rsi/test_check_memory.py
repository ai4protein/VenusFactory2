"""Independent checks against fabricated receipts and synthetic rank tables."""
from contextlib import ExitStack, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.evidence_lab import check_memory as audit


def synthetic(index, expert=False):
    n = 20 if expert else 200
    items = []
    for i in range(n):
        ranks = [(i+j*(index+1)) % n + 1 for j in range(5)]
        credit = ((i+3*index) % 8)
        if expert:
            items.append([*ranks, 5000 * (credit % 3), 10000 * (credit % 3 == 2)])
        else:
            items.append([*ranks, 0 if credit < 4 else credit])
    return dict(topic=str(index), family="F"+str(index % (34 if expert else 570)), items=items,
                annotators=1)


def fake(row, prompt, fields, evidence):
    if row["id"] == "g1-c4-shared":
        raise TimeoutError("Simulated missing usage")
    row.update(exit=0, input_tokens=21, output_tokens=13, total_tokens=34,
               cached_input_tokens=0, reasoning_output_tokens=2, version="test")
    if row["id"] == "g2-c3-permuted":
        return '{"program":"{}"}'
    g, c = [int(v[1:]) for v in row["id"].split("-")[:2]]
    x = g*c+len(prompt)
    program = dict(weights=[x%7, 1, x%4, 3, 1], gate=-750, carry=x%101, cuts=[(x+j)%51-25 for j in range(9)])
    return json.dumps(dict(hypothesis="A", rationale="B", falsifier="C", program=json.dumps(program)))


class Audit(unittest.TestCase):
    def test_request_format(self):
        for weights in ([], [True]*5, [3]*6, [101]*5, [0]*5):
            body = json.dumps(dict(audit.INITIAL, weights=weights))
            with self.assertRaises(ValueError):
                audit.decode(json.dumps(dict(program=body, hypothesis="x", rationale="y", falsifier="z")))
        with self.assertRaises(ValueError):
            audit.loads('{"x":1,"x":1}')
        with self.assertRaises(ValueError):
            audit.loads('{"x":NaN}')
        with self.assertRaises(ValueError):
            audit.compare([1], [True], "types")

    def test_usage(self):
        receipt = dict(input_tokens=21, output_tokens=13, total_tokens=34, cached_input_tokens=7)
        for changes in (dict(total_tokens=35), dict(cached_input_tokens=23), dict(reasoning_output_tokens=17),
                        dict(input_tokens=True), dict(total_tokens=None)):
            with self.assertRaises(ValueError):
                audit.accounting([{**receipt, **changes}])
        blank = dict(input_tokens=None, output_tokens=3, total_tokens=None)
        sums = audit.accounting([blank, receipt])
        self.assertEqual(sums["total_tokens"], dict(known=34, unknown=1))
        self.assertEqual(sums["reasoning_output_tokens"], dict(known=None, unknown=2))

    def test_signal_boundaries_and_action_costs(self):
        for x, y, z, action, expected in ((-100, -20, 3, "rollback", 3),
                                          (-20, 20, 3, "rollback", 3),
                                          (10, -9, -1, "accept", 1),
                                          (10, 5, 0, "accept", 0)):
            self.assertEqual(audit.effect(audit.INITIAL, x, y, z),
                             dict(gains=[x, y, z], action=action, cost=expected))
        self.assertEqual(audit.choice(dict(audit.INITIAL, gate=0), 0, 10000), "reject")
        rule = dict(audit.INITIAL, cuts=[0]*8+[10000])
        self.assertEqual(audit.choice(rule, 10000, 10000), "rollback")

    def test_held_out_validation(self):
        row = synthetic(0, expert=True)
        for replacement in ([1]*7, [1, 1, 1, 1, 1, 0, 10000], [1]*6, [True]*7):
            with self.assertRaises(ValueError):
                audit.Scores([dict(row, items=[replacement]*20)], expert=True)
        with self.assertRaises(ValueError):
            audit.Scores([row, row], expert=True)

    def test_stable_top_ten_and_duplicate_credit(self):
        items = [[i+1, 200-i, i+1, 200-i, i+1, int(i<10)] for i in range(200)]
        scores = audit.Scores([dict(topic="q", family="f", items=items)])
        self.assertEqual(scores.get("f", [1, 0, 0, 0, 0]), 1000)
        self.assertEqual(scores.get("f", [0, 1, 0, 0, 0]), 0)
        # Symmetric rank columns tie rows in opposite halves. The first
        # five left-edge items are counted and the sixth must be absent.
        for i in range(10):
            items[i][5] = i+1
        scores = audit.Scores([dict(topic="q", family="f", items=items)])
        self.assertEqual(scores.get("f", [1, 1, 0, 0, 0]), 5000)

    def test_critical_probability_and_deletions(self):
        self.assertAlmostEqual(audit.critical_t(), 4.5257162586536355, places=11)
        result = audit.contrast([[i+j for i in range(10)] for j in range(6)], audit.critical_t())
        self.assertEqual(result["pp"], 7)
        self.assertEqual(result["leave_chain"], [6.5, 7.5])
        self.assertEqual(result["leave_triple"], [6.5, 7.5])

    def test_full_synthetic_archive(self):
        # The system under test produces the fixture and has no role in the checker.
        from scripts.evidence_lab import run_memory as run, evaluate_memory as evaluate

        with TemporaryDirectory() as tmp, ExitStack() as stack:
            root = Path(tmp).resolve()
            base = root/audit.STUDY
            base.mkdir(parents=True)
            for rel in audit.INPUTS:
                if not rel.endswith(".json"):
                    (root/rel).parent.mkdir(parents=True, exist_ok=True)
                    (root/rel).write_text("fixture\n", encoding="utf8")
            run.save(base/"exclusions.json", {})
            dev = dict(methods=audit.METHODS, rows=[synthetic(i) for i in range(673)])
            (base/"development.json").write_text(json.dumps(dev), encoding="utf8")
            rows = [synthetic(i, expert=True) for i in range(36)]
            meta = dict(topics=36, families=34, methods=audit.METHODS, candidates=720,
                        pool_sizes={"20": 36}, largest=[2, 2]+[1]*8, retained_responses=36, repeated_seeds=0)
            run.save(base/"inventory.json", meta)
            stack.enter_context(patch.object(run.runner, "ROOT", root))
            for mod, rel in ((run, "scripts/evidence_lab/run_memory.py"),
                             (run.dm, "src/agent/scientist/evidence_lab/decision_memory.py"),
                             (run.dm.gate, "src/agent/scientist/evidence_lab/feedback_attribution.py"),
                             (run.runner.desktop, "src/agent/scientist/literature_fallback/desktop.py")):
                stack.enter_context(patch.object(mod, "__file__", str(root/rel)))
            with redirect_stdout(StringIO()):
                run.collect(base, complete=fake)
                run.save(base/"transfer.json", dict(rows=rows, meta=meta))
                evaluate.evaluate_sealed(base, write=True)
            report = audit.verify(root)
            self.assertEqual(report["totals"]["attempts"], 102)
            self.assertEqual(report["totals"]["total_tokens"], dict(known=101*34, unknown=1))
            self.assertEqual(report["verified_transitions"], 150)
            self.assertEqual(report["failed_slots"], {"g1-c4-shared": "transport_exception",
                                                       "g2-c3-permuted": "invalid_program"})
            self.assertLess(report["max_abs_error"], 1e-10)
            self.assertEqual(report["triples"], 11)
            self.assertEqual(len(report["estimates"]["strict"]), 8)
            receipt = base/"calls"/"g2-c3-state.json"
            original = receipt.read_bytes()
            receipt.write_bytes(original+b" ")
            with self.assertRaisesRegex(ValueError, "Lock"):
                audit.verify(root)
            receipt.write_bytes(original)
            (base/"calls"/"unknown.pending").touch()
            with self.assertRaisesRegex(ValueError, "extraneous"):
                audit.verify(root)
