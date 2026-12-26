"""End-to-end tests with deterministic fake receipts. Never invokes a model."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.evidence_lab import run_attribution as study

p = study.policy


def reply(rule):
    return json.dumps(dict(program=json.dumps(rule), hypothesis="a", rationale="b", falsifier="c"))


class FeedbackTests(unittest.TestCase):
    def test_grammar_and_boundaries(self):
        self.assertEqual(p.parse(reply(p.INITIAL)), p.INITIAL)
        for bad in [dict(carry=True), dict(gate=-10002), dict(cuts=[0]*8),
                    dict(cuts=[True]*9), dict(cuts=[-10002]*9), dict(cuts=[0]*9, extra=1)]:
            with self.assertRaises(ValueError):
                p.parse(reply({**p.INITIAL, **bad}))
        with self.assertRaises(ValueError):
            p.parse('{"program": "x",' + reply(p.INITIAL)[1:])
        signals = [-1, 0, 1]
        self.assertEqual([p.cell(x, y) for x in signals for y in signals], list(range(9)))
        self.assertEqual(p.act(p.INITIAL, 0, 1), "reject")
        self.assertEqual(p.act(p.INITIAL, 1, 0), "rollback")
        self.assertEqual(p.act(p.INITIAL, 1, 1), "accept")
        self.assertEqual(p.act(p.AVERAGE, -1, 1), "rollback")
        self.assertEqual(p.act(p.AVERAGE, -1, 2), "accept")

    def test_delayed_error_attribution(self):
        trials = [(1, 1, -3), (1, -1, 7), (-1, 1, 9), (-1, -1, -1)]
        data = p.profile([[trials]], p.INITIAL)
        self.assertEqual(data["++"][-3:], [0, 0, 3])
        self.assertEqual(data["+-"][-3:], [0, 7, 0])
        self.assertEqual(data["-+"][-3:], [9, 0, 0])
        self.assertEqual(p.regret(p.INITIAL, [trials]), p.Fraction(19, 4))
        self.assertEqual(p.regret(p.empirical([[trials]]), [trials]), 0)
        self.assertEqual(p.empirical([]), p.AVERAGE)
        shuffled = p.shuffle(trials, "fixed")
        self.assertEqual(shuffled, p.shuffle(trials, "fixed"))
        self.assertEqual(sorted(x[2] for x in trials), sorted(x[2] for x in shuffled))
        for a, b in zip(trials, shuffled, strict=True):
            self.assertEqual(a[:2], b[:2])
            self.assertNotEqual(a[-1], b[-1])

    def test_rule_can_reject_or_roll_back_its_own_replacement(self):
        good, bad = [[(-1, 2, 3)]], [[(-1, 2, -3)]]
        for blocks, action in (([good, good], "accept"), ([bad, good], "reject"), ([good, bad], "rollback")):
            r = p.advance(p.INITIAL, p.AVERAGE, blocks)
            self.assertEqual(r["action"], action)
            self.assertEqual(r["after"], p.AVERAGE if action == "accept" else p.INITIAL)
        self.assertEqual(p.advance(p.INITIAL, None, [good, bad], "failed")["after"], p.INITIAL)


def sample():
    return [dict(family=str(i), topic="q"+str(i), year=2017 if i < 147 else 2020, gold=4,
                 hits=[(i+j)%5 for j in range(9)]) for i in range(240)]


class TrialTests(unittest.TestCase):
    def test_leakage_and_groups(self):
        rows = sample()
        rows.append(dict(rows[0], topic="repeat", year=2021))
        design, original, sham = study.development(rows)
        self.assertEqual(design["mixed"], ["0"])
        self.assertEqual(len(design["later"]), 31)
        self.assertFalse({frozenset(r) for r in study.pairs(True)} & {frozenset(r) for r in study.pairs(False)})
        for row in rows:
            if row["year"] > 2018:
                row["hits"] = [0]*9
        self.assertEqual((design, original, sham), study.development(rows))
        for c in study.CHAINS:
            trios = design["training"][str(c)]["trios"]
            used = set(sum(trios, []))
            self.assertEqual(len(used), len(trios)*3)
            self.assertFalse(used & set(sum(design["later"], [])))
        with self.assertRaises(ValueError):
            study.development(rows + [rows[2]])

    def test_complete_study_duplicates_failures_and_sealing(self):
        with TemporaryDirectory() as temp:
            base = Path(temp)
            study.save(base/"cohort.json", dict(rows=sample()))
            attempted = []

            def fake(row, prompt, fields, evidence):
                self.assertTrue(evidence)
                attempted.append(row["id"])
                if row["id"] == "g1-c1-shared":
                    raise TimeoutError()
                if row["id"] == "g3-c2-truth":
                    return "invalid"
                row.update(total_tokens=8, input_tokens=6, output_tokens=2)
                return reply(p.AVERAGE)

            with patch.object(study, "plan", lambda base, design:
                              dict(design=design, slots=[n for i in range(1, 5) for _, _, n in study.schedule(i)])):
                study.run(base, complete=fake, workers=3)
                self.assertEqual(len(set(attempted)), 60)
                self.assertFalse((base/"results.json").exists())
                study.run(base, open_test=True)
                study.run(base, complete=fake)
                self.assertEqual(len(attempted), 60)
                history = study.read(base/"decisions.json")["histories"]
                for arm in study.ARMS:
                    self.assertEqual(history["1-"+arm][0]["action"], "failed")
                self.assertEqual(history["2-truth"][2]["error"], "invalid_program")
                self.assertEqual(study.read(base/"results.json")["panel"]["proposals"], 14)
                def receipt(slot):
                    return study.read(base/"calls"/(slot+".json"))
                self.assertNotIn('"previous":{}', receipt("g2-c2-sham")["prompt"])
                self.assertIn('"previous":{}', receipt("g2-c2-state")["prompt"])
                with (base/"calls"/"g2-c2-truth.json").open("a") as stream:
                    stream.write(" ")
                with self.assertRaises(ValueError):
                    study.run(base, complete=fake)
                self.assertEqual(len(attempted), 60)
