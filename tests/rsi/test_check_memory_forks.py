"""Fabricated paired continuations, including failures and resealed tampering."""
from contextlib import ExitStack, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.evidence_lab import check_memory_forks as checker

audit = checker.audit


def synthetic(i, expert=False):
    size = 20 if expert else 200
    items = []
    for k in range(size):
        ranks = [(k+(i+1)*j) % size + 1 for j in range(5)]
        value = (k+3*i) % 8
        labels = [5000*(value % 3), 10000*(value % 3 == 2)] if expert else [value if value > 3 else 0]
        items.append(ranks+labels)
    return dict(topic=str(i), family=f"family-{i%570}", annotators=1, items=items)


def fake(row, prompt, fields, evidence):
    name = row["id"]
    if name in ("fork-g2-c1-replay", "g1-c5-shared"):
        raise TimeoutError("Simulated transport failure")
    row.update(exit=0, input_tokens=17, output_tokens=11, total_tokens=28, version="synthetic",
               cached_input_tokens=4, reasoning_output_tokens=3)
    if name == "fork-g3-c3-record":
        return "{}"
    n = int(audit.digest(name)[:5], 16)
    program = dict(weights=[n%4, 1, n%7, 2, 1], carry=n%101, gate=-750,
                   cuts=[(n+i)%51-25 for i in range(9)])
    return json.dumps(dict(hypothesis="a", rationale="b", falsifier="c", program=json.dumps(program)))


def archive(root):
    # Generate the archive with the production code. No production imports in the verifier.
    from scripts.evidence_lab import memory_forks as driver, evaluate_memory

    run = driver.run
    base = root/audit.STUDY
    for path in (*audit.INPUTS, *checker.INPUTS):
        if not path.endswith(".json"):
            f = root/path
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("synthetic\n", encoding="utf8")
    meta = dict(methods=audit.METHODS, topics=151, families=151, candidates=3020,
                largest=[1]*10, pool_sizes={"20": 151}, retained_responses=151, repeated_seeds=0)
    run.save(base/"inventory.json", meta)
    run.save(base/"exclusions.json", {})
    data = dict(methods=audit.METHODS, rows=[synthetic(i) for i in range(673)])
    (base/"development.json").write_text(json.dumps(data), encoding="utf8")
    with ExitStack() as stack, redirect_stdout(StringIO()):
        stack.enter_context(patch.object(run.runner, "ROOT", root))
        for module, path in ((run, "scripts/evidence_lab/run_memory.py"),
                             (run.dm, "src/agent/scientist/evidence_lab/decision_memory.py"),
                             (run.dm.gate, "src/agent/scientist/evidence_lab/feedback_attribution.py"),
                             (run.runner.desktop, "src/agent/scientist/literature_fallback/desktop.py"),
                             (driver, "scripts/evidence_lab/memory_forks.py"),
                             (driver.score_forks, "scripts/evidence_lab/score_forks.py")):
            stack.enter_context(patch.object(module, "__file__", str(root/path)))
        run.collect(base, complete=fake)
        driver.collect(base, complete=fake)
        run.save(base/"transfer.json", dict(rows=[synthetic(i, True) for i in range(151)], meta=meta))
        evaluate_memory.evaluate_sealed(base, write=True)
        driver.evaluate(base, write=True)


class ForkAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name).resolve()
        cls.base = cls.root/audit.STUDY
        cls.folder = cls.base/"forks"
        archive(cls.root)

    def change(self, path, data):
        self.addCleanup(path.write_bytes, path.read_bytes())
        path.write_text(json.dumps(data), encoding="utf8")

    def test_offline_reconstruction(self):
        result = checker.verify(self.root)
        self.assertEqual(result["totals"]["attempts"], 48)
        self.assertEqual(result["totals"]["total_tokens"], dict(known=47*28, unknown=1))
        self.assertEqual(result["failed_slots"], {"fork-g2-c1-replay": "transport_exception",
                                                  "fork-g3-c3-record": "invalid_program"})
        for arm in checker.ARMS:
            self.assertEqual(result["by_arm"][arm]["attempts"], 24)
        estimates = result["estimates"]
        self.assertEqual(estimates["all"]["pairs"], 24)
        self.assertEqual(estimates["all"]["both_valid"], 22)
        self.assertEqual(estimates["identical"]["pairs"]+estimates["different"]["pairs"], 24)
        self.assertLess(result["max_abs_error"], 1e-10)

    def test_extra_slot(self):
        path = self.folder/"calls"/"retry.pending"
        path.write_bytes(b"{}")
        self.addCleanup(path.unlink)
        with self.assertRaisesRegex(ValueError, "extraneous"):
            checker.ledger(self.root)

    def test_mismatched_parent(self):
        self.change(self.base/"decisions.json", {})
        with self.assertRaisesRegex(ValueError, "dispatch.sha.decisions"):
            checker.ledger(self.root)

    def test_changed_history_after_reseal(self):
        name = "fork-g4-c1-record"
        path = self.folder/"calls"/(name+".json")
        row = audit.loads(audit.content(path))
        prefix, _, context = row["prompt"].rpartition("\n")
        body = audit.loads(context)
        body["history"] = {}
        row["prompt"] = prefix+"\n"+json.dumps(body, sort_keys=True, separators=(",", ":"))
        row["prompt_sha256"] = audit.digest(row["prompt"])
        self.change(path, row)
        with self.assertRaisesRegex(ValueError, "Fork seal"):
            checker.ledger(self.root)
        lock = self.folder/"locked.json"
        seal = audit.loads(audit.content(lock))
        seal["receipts"][name] = audit.digest(audit.content(path))
        self.change(lock, seal)
        _, receipts = checker.ledger(self.root)
        plan = audit.loads(audit.content(self.base/"dispatch.json"))["design"]
        scores = audit.Scores(audit.loads(audit.content(self.base/"development.json"))["rows"])
        histories = audit.loads(audit.content(self.base/"decisions.json"))["histories"]
        with self.assertRaisesRegex(ValueError, name+" history"):
            checker.reconstruct(scores, plan, histories, receipts)

    def test_fabricated_result(self):
        path = self.folder/"results.json"
        outcome = audit.loads(audit.content(path))
        outcome["groups"]["all"]["retained"]["risk"]["pp"] += 1
        self.change(path, outcome)
        # Isolate the fork check. Full parent validation runs in test_offline_reconstruction.
        with patch.object(audit, "verify", return_value={
                "transfer_sha256": audit.digest(audit.content(self.base/"transfer.json"))}):
            with self.assertRaisesRegex(ValueError, "Fork evaluation.groups.all.retained.risk.pp"):
                checker.verify(self.root)

    def test_measure_sign_and_pair_weight(self):
        rows = [(1, [0, 0], [20, 20]), (1, [10, 10], [0, 0]), (2, [10, 10], [10, 10])]
        risk = checker.measure(rows, 10, -1)
        self.assertEqual(risk["paired"], dict(wins=1, losses=1, ties=1))
        self.assertAlmostEqual(risk["pp"], 1/3)
        self.assertEqual(risk["by_chain"], {"1": 0.5, "2": 0})
        self.assertEqual(risk["leave_chain"], [0, 0.5])
        self.assertAlmostEqual(checker.measure(rows, 10, 1)["pp"], -1/3)
        self.assertIsNone(checker.measure([], 10, 1)["pp"])


if __name__ == "__main__":
    unittest.main()
