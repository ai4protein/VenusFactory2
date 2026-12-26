"""First-stage reachability, reactive proposals, independence and complete evidence."""
from collections import Counter
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.evidence_lab import run_trial_learning as run
from scripts.evidence_lab import fetch_trial_titles as fetch

p = run.policy
program = dict(seed=dict(p.START), axis=[30, 10]+[1]*9, window=2)


def answer(obj):
    return json.dumps(dict(hypothesis="one", rationale="two", falsifier="three", program=json.dumps(obj)))


def complete(row, prompt, fields, evidence):
    if row["id"] == "g3-c2-record":
        raise TimeoutError()
    row.update(version="sim", exit=0, input_tokens=1, output_tokens=2, total_tokens=3,
               cached_input_tokens=0, reasoning_output_tokens=0)
    return "{}" if row["id"] == "g4-c3-state" else answer(program)


class TrialTests(unittest.TestCase):
    def test_outcomes(self):
        for (x, y, z), expected in (
                ((0, 80, 12), ("reject", (80, 12, 0, 0, 0))),
                ((5, -5, 9), ("rollback", (0, 0, 5, 0, 9))),
                ((10, -4, -7), ("accept", (0, 0, 4, 7, 0)))):
            self.assertEqual(p.outcomes(p.START, x, y, z), expected)
        for x, y, z in product((-100, 0, 100), repeat=3):
            label, costs = p.outcomes(p.START, x, y, z)
            self.assertEqual(sum(costs), max(y, 0)+max(z, 0)-(x>0)*y-((x>0) and (x+y>0))*z)
            self.assertEqual(label, p.outcomes(p.START, x, y, -z)[0])

    def test_invalid_programs(self):
        self.assertEqual(p.parse(answer(program)), program)
        for bad in (dict(program, window=True), dict(program, axis=[0]*11),
                    dict(program, axis=[1, 101]+[1]*9), dict(program, axis=[1]*10),
                    dict(program, seed=dict(p.START, gate=-10002)), dict(program, window=0),
                    dict(program, extra=2), dict(program, seed=dict(p.START, cuts=[True]*9))):
            with self.assertRaises(ValueError):
                p.parse(answer(bad))
        with self.assertRaises(ValueError):
            p.parse('{"program":"{}", "program":"{}"}')

    def test_fit_and_window(self):
        pos = Counter({(-10, 100, 100): 8})
        neg = Counter({(-10, -100, -200): 1})
        _, empty = p.propose(program, [])
        self.assertEqual(empty["step"], 0)
        _, recent = p.propose(dict(program, window=1), [pos]*3+[neg]*3)
        _, full = p.propose(program, [pos]*3+[neg]*3)
        self.assertEqual(recent["step"], 0)
        self.assertEqual(full["step"], -1)
        self.assertEqual(len(full["candidates"]), 5)
        edge = dict(program, seed=dict(p.START, gate=10000, carry=0))
        self.assertEqual(p.propose(edge, [neg])[1]["candidates"][4]["gate"], 10000)

    def test_empirical_minimum(self):
        panel = Counter({(-8, 100, -33): 5, (0, 15, 30): 6, (13, -20, 3): 9})
        fit = p.empirical([panel])
        self.assertEqual(p.cost(fit, panel),
                         min(p.cost(dict(fit, gate=t), panel) for t in range(-20, 20)))
        self.assertLessEqual(p.cost(fit, panel), p.cost(p.START, panel))

    def test_causal_boundary(self):
        a = Counter({(12, -8, 15): 2})
        b = Counter({(88, 9, -70): 1})
        for first in (a, b):
            left, right = [p.evolve(p.START, program, None, [a]*3, [first, b, end]) for end in (a, b)]
            for k in ("search", "proposal", "during", "after", "action"):
                self.assertEqual(left[k], right[k])
        event = p.evolve(p.START, None, "timeout", [], [a, a, a])
        self.assertEqual(event["before"], event["after"])
        self.assertIsNone(event["proposal"])

    def test_shuffled_signals(self):
        rows = [(x, x+1, x-1) for x in range(5)]
        shifted = p.shuffled(rows, "fixed")
        self.assertTrue(all(t[0] == u[0] and t[1:] != u[1:] for t, u in zip(rows, shifted)))
        self.assertEqual(sorted(t[1:] for t in rows), sorted(t[1:] for t in shifted))
        self.assertEqual(p.shuffled(rows[:1], "fixed"), rows[:1])
        h = p.evolve(p.START, program, None, [], [Counter(rows)]*3)
        items = [[rows]]*3
        self.assertEqual(p.memory("state", 1, [h], items), {})
        self.assertNotEqual(p.memory("record", 1, [h], items), p.memory("shuffled", 1, [h], items))

    def test_source_integrity(self):
        page = dict(hitCount=1, resultList={"result": [dict(id="42", source="MED", title="Protein",
                    firstPublicationDate="2025-01-01", isOpenAccess="Y", hasReferences="Y", author="private")]})
        data = fetch.parse(page, False)
        self.assertNotIn("author", data["items"][0])
        with patch.object(fetch, "LIMIT", 1):
            self.assertEqual(fetch.select([data], set())["selected"], ["42"])
            with self.assertRaises(ValueError):
                fetch.select([data], {42})
            with self.assertRaises(ValueError):
                fetch.select([data, data], set())
        with TemporaryDirectory() as d, patch.object(fetch, "urlopen") as call:
            with self.assertRaises(FileNotFoundError):
                fetch.Bibliography(Path(d)).reviews()
            call.assert_not_called()


class ReplayTests(unittest.TestCase):
    def material(self, folder):
        rows = [[(1, -1, 5), (-10, 7, 9), (0, -5, -10)]]
        return {}, {c: ([rows]*15, [Counter(rows[0])]*15) for c in run.CHAINS}

    def test_archive(self):
        with TemporaryDirectory() as d, patch.object(run, "design", self.material), \
                patch.object(run, "manifest", lambda *args: dict(
                    slots=[k for i in run.STEPS for _, _, k in run.order(i)])):
            path = Path(d)
            result = run.collect(path, complete=complete, workers=3)
            self.assertEqual(len(result["usage"]), 78)
            self.assertEqual(sum(v["total_tokens"] or 0 for v in result["usage"].values()), 231)
            self.assertEqual(result["usage"]["g3-c2-record"]["error"], "transport_exception")
            self.assertEqual(result["usage"]["g4-c3-state"]["error"], "invalid_generator")
            self.assertEqual(result, run.collect(path))
            with patch.object(run.old.runner, "invoke", side_effect=AssertionError("called")):
                run.collect(path, complete=complete)
            extra = path/"calls"/"trial.pending"
            extra.write_bytes(b"{}")
            with self.assertRaises(ValueError):
                run.collect(path)
            extra.unlink()
            key = path/"calls"/"g1-c1-shared.json"
            info = run.read(key)
            info["input_tokens"] = 0
            key.write_text(json.dumps(info), encoding="utf8")
            with self.assertRaises(ValueError):
                run.collect(path)

    def test_disallow_open_outcomes(self):
        with TemporaryDirectory() as d, patch.object(run, "design", self.material), \
                patch.object(run, "manifest", return_value={}):
            path = Path(d)
            (path/"panel.json").touch()
            with self.assertRaisesRegex(ValueError, "Exposure"):
                run.collect(path, complete=complete)

    def test_usage_and_identity(self):
        valid = dict(id="a", prompt="a", prompt_sha256=run.old.receipts.sha("a"),
                     input_tokens=3, output_tokens=7, total_tokens=10, exit=0,
                     requested="gpt-6.3-astra", effort="ultra", raw=answer(program))
        valid["answer_sha256"] = run.old.receipts.sha(valid["raw"])
        self.assertEqual(run.interpret(valid, "a", "a"), (program, None))
        for key, value in (("prompt","z"), ("raw","z"), ("cached_input_tokens",4),
                           ("exit",1), ("requested","unknown"), ("input_tokens", True), ("total_tokens",9)):
            with self.assertRaises(ValueError):
                run.interpret(dict(valid, **{key:value}), "a", "a")
