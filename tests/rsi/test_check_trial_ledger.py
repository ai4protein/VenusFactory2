"""No provider or study files. Rebuild a complete ledger from generated numerical inputs."""
from collections import Counter
from contextlib import ExitStack, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.evidence_lab import check_trial_ledger as verifier


def sample(i, expert=False):
    n = 20 if expert else 200
    items = []
    for j in range(n):
        ranks = [n-j, j+1, (j+i+1) % n+1, (i-j) % n+1, (n-j+5*i) % n+1]
        if expert:
            credit = ((j+3*i) % 7) % 3
            labels = [5000*credit, 10000*int(credit == 2)]
        else:
            index = (j+7*i) % n if i % 4 == 0 else j
            labels = [index+1 if index < 10 else 0]
        items.append([*ranks, *labels])
    return dict(topic=str(i), family=f"f{i}", items=items)


def answer(program):
    return json.dumps(dict(hypothesis="one", rationale="two", falsifier="three", program=json.dumps(program)))


def fake(row, prompt, fields, evidence):
    if row["id"] == "g1-c3-shared":
        raise TimeoutError("Synthetic unavailable call")
    row.update(input_tokens=35, output_tokens=18, total_tokens=53, reasoning_output_tokens=4,
               cached_input_tokens=12, exit=0, version="test")
    if row["id"] == "g2-c4-shuffled":
        return "{}"
    if row["id"] == "g4-c5-state":
        return "a"*8001
    x = int(verifier.audit.digest(prompt)[-4:], 16)
    seed = dict(gate=x%211-103, carry=x%101, cuts=[(x+j)%97-41 for j in range(9)])
    return answer(dict(seed=seed, axis=[x%51, 7, *[j-5 for j in range(9)]], window=1+x%4))


def archive(root):
    # The collector generates only our synthetic fixture. The verifier never calls it.
    from scripts.evidence_lab import run_trial_learning as driver

    original = root/"docs/rsi/decision-memory"
    original.mkdir(parents=True)
    for name in verifier.INPUTS:
        path = root/name
        if path.suffix != ".json":
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("synthetic\n", encoding="utf8")
    historical = [sample(i) for i in range(570)]
    design = driver.old.panel.train_design(driver.old.panel.Panel(historical, source="historical"), driver.CHAINS)
    for name, data in (("dispatch", dict(design=design)), ("development", dict(rows=historical)),
                       ("transfer", dict(rows=[sample(i, True) for i in range(151)]))):
        (original/(name+".json")).write_text(json.dumps(data), encoding="utf8")
    with ExitStack() as stack, redirect_stdout(StringIO()):
        stack.enter_context(patch.object(driver, "ROOT", root))
        for module, file in ((driver, "scripts/evidence_lab/run_trial_learning.py"),
                             (driver.policy, "src/agent/scientist/evidence_lab/trial_learning.py"),
                             (driver.policy.rules, "src/agent/scientist/evidence_lab/feedback_attribution.py"),
                             (driver.old.runner.desktop, "src/agent/scientist/literature_fallback/desktop.py")):
            stack.enter_context(patch.object(module, "__file__", str(root/file)))
        driver.collect(root/verifier.STUDY, complete=fake)


class Ledger(unittest.TestCase):
    def test_action_costs_and_withdrawal(self):
        seed = verifier.INITIAL
        self.assertEqual(verifier.outcome(seed, 0, 4, 8), ("reject", [4, 8, 0, 0, 0]))
        self.assertEqual(verifier.outcome(seed, 4, -4, 8), ("rollback", [0, 0, 4, 0, 8]))
        self.assertEqual(verifier.outcome(seed, 4, -3, -7), ("accept", [0, 0, 3, 7, 0]))
        offer = dict(seed=dict(seed, gate=-10001, cuts=[-10001]*9), window=1, axis=[1]*11)
        fresh = [Counter({(0, v, v): 1}) for v in (4, -5, 8)]
        event = verifier.transition(seed, offer, None, "synthetic", [], fresh)
        self.assertEqual(event["gains"], [4, -5, 8])
        self.assertEqual(event["costs"], [0, 0, 5, 0, 8])
        self.assertEqual(event["during"], offer["seed"])
        self.assertEqual(event["after"], seed)
        failed = verifier.transition(seed, None, "failed", "synthetic", [], fresh)
        self.assertFalse("during" in failed or "action" in failed)
        self.assertEqual(failed["after"], seed)

    def test_clipping_window_and_ties(self):
        seed = dict(gate=10000, carry=99, cuts=[-9999]*9)
        gen = dict(seed=seed, axis=[5000, 20, *[-10000]*9], window=1)
        selected, log = verifier.nominate(gen, [])
        self.assertEqual(selected, seed)
        self.assertEqual(log["candidates"][2], dict(gate=10000, carry=100, cuts=[-10001]*9))
        self.assertEqual(log["costs_bp"], [])
        blocks = [Counter({(2, -1000, -1000): 1})]*3+[Counter({(2, 5, 4): 1})]*3
        offer = dict(seed=verifier.INITIAL, axis=[10, *[0]*10], window=1)
        self.assertEqual(verifier.nominate(offer, blocks)[1]["step"], 0)
        self.assertEqual(verifier.nominate(dict(offer, window=2), blocks)[1]["step"], 1)
        blocks[-1] = Counter({(2, -7, -9): 3})
        self.assertEqual(verifier.nominate(offer, blocks)[1]["step"], 1)

    def test_generator_bounds(self):
        gen = dict(seed=verifier.INITIAL, window=2, axis=[3]*11)
        self.assertEqual(verifier.generator(answer(gen)), gen)
        for change in (dict(seed=dict(verifier.INITIAL, gate=False)), dict(axis=[0]*11),
                       dict(axis=[1, 101, *[0]*9]), dict(axis=[1]*10), dict(window=False), dict(window=5)):
            with self.assertRaises(ValueError):
                verifier.generator(answer({**gen, **change}))

    def test_empirical_minimum(self):
        sample = Counter({(-2, 3, 5): 2, (1, -3, 4): 8, (2, 1, -10): 7, (3, -1, 1): 6})
        fit = verifier.empirical([sample])
        totals = [0]*9
        for (x, y, z), count in sample.items():
            totals[4+3*((x > 0)-(x < 0))+(y > 0)-(y < 0)] += count*z
        cuts = [-10001 if v > 0 else 10000 if v < 0 else 0 for v in totals]
        choices = [verifier.INITIAL]+[dict(gate=g, carry=50, cuts=values)
                                      for values in ([0]*9, cuts) for g in (-10001, -2, 1, 2, 3)]
        self.assertEqual(fit, min(choices, key=lambda r: verifier.numerator(r, sample)))

    def test_feedback_rotates_pairs_only(self):
        cases = [(1, 2, 3), (4, 5, 6), (-8, 9, 10)]
        shuffled = verifier.rotate(cases, "example")
        self.assertEqual([s[0] for s in cases], [s[0] for s in shuffled])
        self.assertCountEqual([s[1:] for s in cases], [s[1:] for s in shuffled])
        self.assertTrue(all(a != b for a, b in zip(cases, shuffled)))
        with self.assertRaisesRegex(ValueError, "window"):
            verifier.context_history(1, "record", [], [cases])

    def test_invalid_token_subsets(self):
        row = dict(input_tokens=20, output_tokens=5, total_tokens=25,
                   cached_input_tokens=10, reasoning_output_tokens=3)
        for altered in (dict(total_tokens=24), dict(input_tokens=True), dict(cached_input_tokens=21),
                        dict(reasoning_output_tokens=6), dict(cached_input_tokens=1.0)):
            with self.assertRaises(ValueError):
                verifier.audit.accounting([{**row, **altered}])

    def test_synthetic_archive(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            archive(root)
            report = verifier.verify(root)
            self.assertEqual(report["verified_transitions"], 120)
            self.assertEqual(report["nominations"], 75)
            self.assertEqual(report["totals"]["attempts"], 78)
            self.assertEqual(report["totals"]["total_tokens"], dict(known=77*53, unknown=1))
            self.assertEqual(report["failed_slots"], {"g1-c3-shared": "transport_exception",
                                                        "g2-c4-shuffled": "invalid_generator",
                                                        "g4-c5-state": "oversize_response"})
            self.assertEqual(report["actions"]["failed"], 5)
            base = root/verifier.STUDY
            decisions = base/"decisions.json"
            original = decisions.read_bytes()
            changed = json.loads(original)
            changed["histories"]["1-record"][0]["search"]["step"] = 1
            decisions.write_text(json.dumps(changed), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "search.step"):
                verifier.verify(root)
            decisions.write_bytes(original)
            target = base/"calls/g2-c2-record.json"
            slot = json.loads(target.read_bytes())
            prefix, _, suffix = slot["prompt"].rpartition("\n")
            wrong = json.loads(suffix)
            wrong["history"] = {}
            slot["prompt"] = prefix+"\n"+json.dumps(wrong, sort_keys=True, separators=(",", ":"))
            slot["prompt_sha256"] = verifier.audit.digest(slot["prompt"])
            with self.assertRaisesRegex(ValueError, "History"):
                verifier.receipt(slot, slot["id"], json.loads(suffix))
            target.write_text(json.dumps(slot), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "Trial seal"):
                verifier.verify(root)
            target.with_suffix(".pending").write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "coverage"):
                verifier.verify(root)


if __name__ == "__main__":
    unittest.main()
