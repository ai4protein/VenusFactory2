"""Hand-computed fixtures for bidirectional policy comparisons. No real receipts."""
import csv
from fractions import Fraction
from itertools import permutations
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.evidence_lab import check_challenge as ch

if __package__:
    from .test_check_transfer import primary_archive, synthetic_transfer, write_table
else:
    from test_check_transfer import primary_archive, synthetic_transfer, write_table


def loss(year, strength):
    """2021 has all zeros. Since 2022 the final third of each sample is positive."""
    n = 100 * (year - 2022)
    hits = n - 100
    base = Fraction(hits, n * 3)
    low = strength * base / (n + strength)
    high = (hits + strength * base) / (n + strength)
    return (2 * low**2 + (high - 1)**2) / 3


def fixture(base):
    """Reuse the balanced artificial samples under distinct IDs and two new policies."""
    def save(path, obj):
        path.write_bytes(json.dumps(obj, sort_keys=True).encode())
        return ch.sha(path.read_bytes())

    primary_archive(base)
    synthetic_transfer(base)
    previous, root = base / "transfer", base / "challenge"
    (root / "calls").mkdir(parents=True)
    (root / "PROTOCOL.md").write_bytes(b"Synthetic ordered pairs")
    rows = (previous / "records.csv").read_text(encoding="utf8").replace("C", "E").replace("D", "F")
    (root / "records.csv").write_bytes(rows.encode())
    groups = {p: [p + str(i) for i in range(3)] for p in "EF"}
    save(root / "provenance.json", dict(sha256=ch.sha(rows.encode()), rows=3000, panels=groups))
    source = base / "challenge.py"
    source.write_bytes(b"# synthetic input")
    files = [*ch.d.CODE, source, root / "PROTOCOL.md", root / "provenance.json", root / "records.csv"]
    inputs = {p.name: ch.sha(p.read_bytes().replace(b"\r\n", b"\n")) for p in files}
    inputs.update(primary_lock=ch.sha((base / "locked.json").read_bytes()),
                  transfer_lock=ch.sha((previous / "locked.json").read_bytes()))
    plan = dict(inputs=inputs, order=[ch.tr.slot(task) for task in ch.CALLS], schedule=[[2023, 2024, 2025]],
                requested=ch.d.prior.MODEL, effort="ultra", probes=4, timeout=360)
    lock = dict(plan=save(root / "dispatch.json", plan), attempts={})
    for task in ch.CALLS:
        panel, endpoint, draw = task
        key = ch.tr.slot(task)
        source = ("C" if panel == "E" else "D") + key[1:]
        row = ch.loads((previous / "calls" / (source + ".json")).read_bytes())
        prompt = row["prompt"]
        for i in range(3):
            prompt = prompt.replace(source[0] + str(i), panel + str(i))
        row.update(id=key, prompt=prompt, prompt_sha256=ch.sha(prompt.encode()))
        if draw == 3:
            row.update(error="timeout", raw=None, total_tokens=None, input_tokens=None, output_tokens=None)
            row.pop("answer_sha256")
        else:
            response = json.loads(row["raw"])
            spec = {**ch.d.exact.START, "threshold": 2 if draw == 1 else 0, "prior": 3 - draw}
            response["program"] = json.dumps(spec)
            raw = json.dumps(response)
            row.update(raw=raw, answer_sha256=ch.sha(raw.encode()))
        lock["attempts"][key] = save(root / "calls" / (key + ".json"), row)
    save(root / "locked.json", lock)
    decisions, totals = [], []
    strengths = [24, 2, 1, 24]
    for panel, endpoint in ch.TASKS:
        for i, j in permutations(range(4), 2):
            changes = {y: float(loss(y, strengths[i]) - loss(y, strengths[j])) for y in (2023, 2024, 2025)}
            for learner in (1, 2, 3):
                for g in range(5):
                    # A zero gate blocks all frozen decisions and all proposals
                    # originating from program 1, whose inherited threshold is 2.
                    if not g or i == 1:
                        action = "reject"
                    else:
                        action = "accept" if strengths[j] < strengths[i] else "rollback"
                    gain = changes[2025]
                    label = "tie" if gain == 0 else "false_reject" if gain > 0 and action == "reject" else "correct"
                    decisions.append(dict(task=f"{panel}-{endpoint}", parent=i, candidate=j, learner=learner,
                                          generation=g, decision=action, mistake=label, gate_gain=changes[2023],
                                          audit_gain=changes[2024], feedback_gain=gain,
                                          regret=gain if label == "false_reject" else 0.0,
                                          frozen="reject", frozen_regret=max(0.0, gain)))
    remaining = float(loss(2025, 2) - loss(2025, 1)) / 12
    reduction = float(2 * loss(2025, 24) - loss(2025, 2) - loss(2025, 1)) / 6
    for g in range(5):
        totals.append(dict(section="all", generation=g, valid=144, accept=48 if g else 0,
                           reject=36 if g else 144, rollback=60 if g else 0, false_accept=0,
                           false_reject=12 if g else 60, false_rollback=0, tie=24, correct=108 if g else 60,
                           regret=remaining if g else remaining + reduction, reduction=reduction if g else 0,
                           se=0, changed=108 if g else 0, switches=48 if g else 0,
                           helped=48 if g else 0, hurt=0, accuracy=0.9 if g else 0.5))
    write_table(root / "decisions.csv", decisions)
    write_table(root / "contrasts.csv", totals)


class ChallengeTests(unittest.TestCase):
    def test_seals_required_before_reading(self):
        with TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "locked"):
                ch.audit(tmp)

    def test_full_artificial_experiment_and_binding(self):
        with TemporaryDirectory() as tmp, patch.object(ch, "SOURCE", Path(tmp) / "challenge.py"), \
                patch.object(ch.d, "PREFIX", ch.sha(b"Synthetic\nEvidence:\n")):
            base = Path(tmp)
            fixture(base)
            report = ch.audit(base)
            self.assertEqual(report["ordered_pairs"], 48)
            self.assertEqual(report["decisions"], 720)
            self.assertEqual(report["substitutions"], {"timeout": 4})
            self.assertEqual(report["pooled"][4]["switches"], 48)
            self.assertEqual(report["pooled"][4]["changed"], 108)
            self.assertLessEqual(report["max_abs_error"], 1e-12)
            file = base / "transfer/locked.json"
            file.write_bytes(file.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "Prior lock"):
                ch.archives(base)

    def test_cohort_overlap(self):
        raw = b"id\nshared\n"
        inputs = {"records.csv": raw, "provenance.json": json.dumps(
            dict(sha256=ch.sha(raw), panels={"E": ["a", "b", "c"], "F": ["d", "e", "f"]}))}
        with self.assertRaisesRegex(ValueError, "overlaps"):
            ch.articles(inputs, {"shared"})

    def test_duplicate_proposals_are_separate_slots(self):
        candidate = {**ch.d.exact.START, "prior": 2}
        def answer(policy):
            return dict(raw=json.dumps(dict(hypothesis="H", rationale="R", falsifier="F", program=json.dumps(policy))))
        records = {f"E-pdf-{i}-1-probe": answer(policy)
                   for i, policy in enumerate((candidate, candidate, ch.d.exact.START), 1)}
        with patch.object(ch.tr, "check_request", return_value=0):
            specs, errors, _ = ch.programs(records, ("E", "pdf"), [])
        self.assertEqual(specs, [ch.d.exact.START, candidate, candidate, ch.d.exact.START])
        self.assertEqual(errors, {"repeated_policy": 1})

    def test_duplicate_and_tampered_aggregate_rows(self):
        with TemporaryDirectory() as root:
            row = dict.fromkeys(ch.METRICS, 0)
            row.update(section="all", accuracy=None)
            path = Path(root) / "contrasts.csv"
            for rows in ([row, row], [{**row, "se": 1.1e-12}], [{**row, "accuracy": 0}]):
                write_table(path, rows)
                with self.assertRaises(ValueError):
                    ch.check_pooled(path, [row])


if __name__ == "__main__":
    unittest.main()
