"""All attribution fixtures are synthetic. Never open the actual study."""
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.evidence_lab import check_attribution as audit

PREFIX = "Fictional instructions for a unit test.\n"


def questions():
    rows = [dict(topic=f"t{i}", family=f"f{i}", year=2018 if i < 145 else 2021, gold=10,
                 hits=[(i*i + i*j + 3*j*j) % 11 for j in range(9)]) for i in range(236)]
    return rows + [dict(rows[0], topic="other", gold=20),
                   dict(rows[1], topic="old", family="both"),
                   dict(rows[2], topic="new", family="both", year=2019)]


def dump(path, obj):
    path.write_text(json.dumps(obj, sort_keys=True), encoding="utf-8")


def hash_file(path):
    return sha256(path.read_bytes()).hexdigest()


def seal(base):
    dump(base/"locked.json", dict(dispatch=hash_file(base/"dispatch.json"),
                                   receipts={p.stem: hash_file(p) for p in (base/"calls").iterdir()}))


def synthetic(root):
    base = root/audit.STUDY
    (base/"calls").mkdir(parents=True)
    for name in audit.INPUTS:
        path = root/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"test data only")
    rows = questions()
    dump(base/"cohort.json", dict(rows=rows))
    design, means = audit.layout(rows)
    slots = [slot for g, c, a, slot in audit.schedule()]
    dump(base/"dispatch.json", dict(sha={p: hash_file(root/p) for p in audit.INPUTS}, design=design,
                                   slots=slots, model=audit.MODEL, timeout=360, effort="ultra"))
    calls, states = {}, {}
    for g, c, arm, name in audit.schedule():
        train = audit.panels(means, design["training"][str(c)]["trios"], design["development_pairs"])
        blocks = [train[b::8] for b in range(8)]
        old = states.get((c, arm), audit.INITIAL)
        past = []
        for b in range(2*g-2):
            for i, group in enumerate(blocks[b]):
                if arm == "truth":
                    past.append(group)
                if arm == "sham":
                    past.append(audit.derange(group, f"{c}|{b}|{i}"))
        prompt = PREFIX + json.dumps(dict(chain=c, generation=g, current=old,
                                          previous=audit.history(old, past) if past else {}),
                                     separators=(",", ":"), sort_keys=True)
        rule = dict(gate=-10001, cuts=[0]*9, carry=(g*c*19) % 101)
        raw = json.dumps(dict(program=json.dumps(rule), rationale="a", hypothesis="b", falsifier="c"))
        row = dict(id=name, prompt=prompt, prompt_sha256=audit.digest(prompt), requested=audit.MODEL,
                   effort="ultra", input_tokens=15, output_tokens=5, total_tokens=20,
                   cached_input_tokens=7, reasoning_output_tokens=1)
        if name == "g1-c1-shared":
            row.update(output_tokens=None, total_tokens=None, error="transport_exception",
                       reasoning_output_tokens=None)
        else:
            if name == "g2-c3-truth":
                raw = "invalid"
            row.update(raw=raw, answer_sha256=audit.digest(raw))
        calls[name] = row
        dump(base/"calls"/(name+".json"), row)
        error = row.get("error")
        proposal, error = (None, error) if error else audit.parse(raw)
        updated = audit.transition(old, proposal, blocks[2*g-2:2*g], error)["after"]
        for a in (audit.ARMS[:3] if g == 1 else [arm]):
            states[c, a] = updated
    seal(base)
    decisions, _ = audit.reconstruct(design, means, calls)
    dump(base/"decisions.json", decisions)
    test = audit.panels(means, design["later"], design["evaluation_pairs"])
    dump(base/"results.json", audit.score(decisions["histories"], test))
    return base


class AttributionAudit(unittest.TestCase):
    def test_family_independence_and_invalid_counts(self):
        rows = questions()
        design, scores = audit.layout(rows)
        self.assertEqual(design["mixed"], ["both"])
        self.assertEqual(len(design["later"]), 30)
        self.assertEqual(len(design["training"]["1"]["trios"]), 48)
        self.assertEqual(len(design["development_pairs"]), 10)
        self.assertEqual(len(design["evaluation_pairs"]), 14)
        self.assertEqual(scores["f0"][1], Fraction(9, 40))
        with self.assertRaisesRegex(ValueError, "Repeated"):
            audit.layout([*rows, rows[0]])
        with self.assertRaisesRegex(ValueError, "Invalid hit"):
            audit.layout([dict(rows[0], hits=[True]*9)])
        with self.assertRaisesRegex(ValueError, "Too few"):
            audit.layout(rows[:144])

    def test_sham_donors_and_cell_costs(self):
        rows = [[i, -i, i+10] for i in range(10)]
        shuffled = audit.derange(rows, "2|1|4")
        self.assertEqual(sorted(v[2] for v in shuffled), list(range(10, 20)))
        for old, new in zip(rows, shuffled, strict=True):
            self.assertEqual(old[:2], new[:2])
            self.assertNotEqual(old[2], new[2])
        past = [[[-1, 1, 30], [1, 0, 10], [1, 1, -5], [3, 2, 2]]]
        history = audit.history(audit.INITIAL, past)
        self.assertEqual(history["-+"], [1, -1, 1, 30, 30, 0, 0])
        self.assertEqual(history["+0"], [1, 1, 0, 10, 0, 10, 0])
        self.assertEqual(history["++"], [2, 4, 3, -3, 0, 0, 5])
        self.assertEqual(audit.empirical(past)["cuts"], [0, 0, -10001, 0, 0, 0, 0, -10001, 10000])

    def test_admission_and_final_choice(self):
        replace = dict(gate=-10001, cuts=[-10001]*9, carry=0)
        loss, good = [[[-4, 5, -100]]], [[[-4, 5, 100]]]
        for pair, label in (([loss, good], "reject"), ([good, loss], "rollback"), ([good, good], "accept")):
            row = audit.transition(audit.INITIAL, replace, pair, None)
            self.assertEqual(row["action"], label)
            self.assertEqual(row["after"], replace if label == "accept" else audit.INITIAL)
        panel = [[(-1, -2, -15), (1, 3, -4), (-4, 10, 20), (0, 0, 5)]]
        initial, old = audit.evaluate([audit.INITIAL], panel)
        mean, _ = audit.evaluate([dict(audit.INITIAL, gate=-10001, carry=50)], panel, old)
        self.assertEqual(initial["regret_pp"], 29/400)
        self.assertEqual(mean["changed_actions"], 3)
        self.assertEqual(mean["changed_choices"], 1)
        self.assertEqual(mean["adjacent_gain_pp"], 20/400)
        self.assertEqual(mean["paired"], dict(wins=1, losses=0, ties=3))

    def test_independent_margins_and_quantile(self):
        data = {(c, k, j): 100*(c+k+j) for c in range(6) for k in range(3) for j in range(2)}
        stats = audit.estimate(data, "sham")
        self.assertEqual(stats["pp"], 4)
        self.assertEqual(stats["by_chain"], [1.5, 2.5, 3.5, 4.5, 5.5, 6.5])
        self.assertEqual(stats["leave_proposal_pp"], [4.5, 3.5])
        self.assertAlmostEqual(stats["chain_se"]**2, 3.5/6)
        self.assertAlmostEqual(stats["cluster_se"]**2, 1/3)
        self.assertAlmostEqual(audit.quantile(), 4.219309115883429, places=12)

    def test_usage_and_response_limits(self):
        unknown = audit.accounting([{}, dict(input_tokens=3)])
        self.assertEqual(unknown["total_tokens"], dict(unknown=2, reported_sum=None))
        self.assertEqual(unknown["input_tokens"], dict(unknown=1, reported_sum=3))
        for item in [dict(input_tokens=1, total_tokens=1), dict(input_tokens=2, output_tokens=3),
                     dict(input_tokens=3, cached_input_tokens=4), dict(output_tokens=True)]:
            with self.assertRaises(ValueError):
                audit.accounting([item])
        self.assertEqual(audit.parse("[]"), (None, "invalid_program"))
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            audit.loads('{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError, "Nonfinite"):
            audit.loads("[NaN]")

    @patch.object(audit, "INSTRUCTION", audit.digest(PREFIX))
    def test_synthetic_archive_and_forged_history(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            base = synthetic(root)
            result = audit.verify(root)
            self.assertEqual(result["verified_upgrades"], 96)
            self.assertEqual(result["totals"]["attempts"], 60)
            self.assertEqual(result["totals"]["total_tokens"], dict(reported_sum=1180, unknown=1))
            self.assertEqual(result["failed_slots"], {"g1-c1-shared": "transport_exception",
                                                       "g2-c3-truth": "invalid_program"})
            path = base/"calls"/"g4-c1-sham.json"
            row = json.loads(path.read_bytes())
            data = json.loads(row["prompt"].splitlines()[-1])
            data["previous"]["--"][3] += 1
            row["prompt"] = PREFIX + json.dumps(data, separators=(",", ":"), sort_keys=True)
            row["prompt_sha256"] = audit.digest(row["prompt"])
            dump(path, row)
            with self.assertRaisesRegex(ValueError, "seal/receipts"):
                audit.verify(root)
            seal(base)
            with self.assertRaisesRegex(ValueError, "history differs"):
                audit.verify(root)

    @patch.object(audit, "INSTRUCTION", audit.digest(PREFIX))
    def test_modified_outcome_and_input(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            base = synthetic(root)
            path = base/"results.json"
            result = json.loads(path.read_bytes())
            result["contrasts"]["acceleration"]["pp"] += .001
            dump(path, result)
            with self.assertRaisesRegex(ValueError, "acceleration/pp"):
                audit.verify(root)
            (base/"PROTOCOL.md").write_text("changed", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "dispatch/sha"):
                audit.verify(root)
