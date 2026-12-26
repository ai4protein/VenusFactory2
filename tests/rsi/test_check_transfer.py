"""Synthetic controls for the fully independent transfer replay."""
import csv
from fractions import Fraction
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.evidence_lab import check_transfer as tr

if __package__:
    from .test_check_decisions import synthetic as primary_archive
else:
    from test_check_decisions import synthetic as primary_archive


def write_table(path, rows):
    with path.open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def known_gain(year):
    """All labels zero in 2021. One of three fields is positive thereafter."""
    years = year - 2022
    hits = 100 * (years - 1)
    rate = Fraction(hits, 300 * years)

    def loss(prior):
        p = prior * rate / (100 * years + prior)
        q = (prior * rate + hits) / (100 * years + prior)
        return (2 * p**2 + (1 - q)**2) / 3

    return float(loss(24) - loss(2))


def synthetic_transfer(base):
    """Hand-computed archive with 12 identical decisions per learner checkpoint."""
    def save(path, obj):
        path.write_bytes(json.dumps(obj, sort_keys=True).encode())
        return tr.sha(path.read_bytes())

    root = base / "transfer"
    (root / "calls").mkdir(parents=True)
    fields = {p: [p + str(i) for i in range(3)] for p in "CD"}
    sample = []
    for panel, names in fields.items():
        for year in range(2021, 2026):
            for j, field in enumerate(names):
                label = int(j == 2 and year > 2021)
                for i in range(100):
                    sample.append(dict(id=f"{field}-{year}-{i}", year=year, field=field, panel=panel,
                                       journal=f"j{i}", words=5, colon=0, question=0, pdf=label, cited=label))
    write_table(root / "records.csv", sample)
    save(root / "provenance.json", dict(panels=fields, rows=3000, sha256=tr.sha((root / "records.csv").read_bytes())))
    files = tr.d.CODE + [base / "PROTOCOL.md", root / "records.csv", root / "provenance.json"]
    inputs = {p.name: tr.sha(p.read_bytes().replace(b"\r\n", b"\n")) for p in files}
    plan = dict(inputs=inputs, order=[tr.slot(t) for t in tr.TASKS], schedule=[[2023, 2024, 2025]],
                requested=tr.d.prior.MODEL, effort="ultra", timeout=360, probes=4)
    lock = dict(plan=save(root / "dispatch.json", plan), attempts={})
    decisions, contrasts = [], []
    gain = known_gain(2025)
    for task in tr.TASKS:
        panel, endpoint, draw = task
        name = tr.slot(task)
        summary = tr.d.prior.profile([r for r in sample if r["panel"] == panel and r["year"] < 2023], endpoint)
        prompt = "Synthetic\nEvidence:\n" + json.dumps(dict(
            active=tr.exact.START, emphasis=tr.d.FOCUS[draw], generation=1, past_trials=[],
            flag_at_retrieval=tr.d.FLAGS[endpoint], summary=summary))
        raw = json.dumps(dict(hypothesis="Illustration.", falsifier="Synthetic.", rationale="Synthetic.",
                              program=json.dumps({**tr.exact.START, "prior": 2})))
        receipt = dict(id=name, requested=plan["requested"], effort="ultra",
                       started="2025-01-01T00:00:00Z", finished="2025-01-01T00:00:01Z",
                       prompt=prompt, prompt_sha256=tr.sha(prompt.encode()), raw=raw,
                       answer_sha256=tr.sha(raw.encode()), input_tokens=8, output_tokens=4, total_tokens=12)
        lock["attempts"][name] = save(root / "calls" / (name + ".json"), receipt)
        for learner in (1, 2, 3):
            for g in range(5):
                action = "accept" if g else "reject"
                row = dict(slot=name, task=f"{panel}-{endpoint}", draw=draw, generation=g, arm="probe",
                           learner=learner, decision=action, reason=action, mistake="correct" if g else "false_reject",
                           frozen="reject", previous="accept" if g > 1 else "reject", second="accept",
                           frozen_regret=gain, regret=0 if g else gain)
                for label, year in (("gate", 2023), ("audit", 2024), ("feedback", 2025)):
                    row.update({label + "_year": year, label + "_gain": known_gain(year), label + "_se": 0,
                                label + "_previous": "constant" if year == 2023 else "field",
                                label + "_selected": "constant" if year == 2023 else "field"})
                decisions.append(row)
    save(root / "locked.json", lock)
    groups = {"all": (12, 36, 600)}
    for p in "CD":
        for e in ("pdf", "cited"):
            groups[f"task-{p}-{e}"] = (3, 9, 300)
    for n in (1, 2, 3):
        groups[f"learner-{n}"] = (12, 12, 600)
        groups[f"draw-{n}"] = (4, 12, 600)
    for section, (proposals, n, articles) in groups.items():
        for g in range(5):
            changed = n if g else 0
            contrasts.append(dict(section=section, generation=g, proposals=proposals, opportunities=n,
                                  valid=n, failed=0, accept=changed, reject=n-changed, rollback=0,
                                  false_accept=0, false_reject=n-changed, false_rollback=0, correct=changed,
                                  tie=0, accuracy=1 if g else 0, regret=0 if g else gain, changed=changed,
                                  switches=changed, helped=changed, hurt=0, articles=articles, journals=100,
                                  reduction=gain if g else 0, se=0, vs_previous=gain if g == 1 else 0,
                                  vs_previous_se=0, vs_second=None if g < 2 else 0,
                                  vs_second_se=None if g < 2 else 0))
    write_table(root / "decisions.csv", decisions)
    write_table(root / "contrasts.csv", contrasts)


class TransferTests(unittest.TestCase):
    def test_unlocked_archive_rejected(self):
        with TemporaryDirectory() as folder:
            (Path(folder) / "locked.json").write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "Both experiments"):
                tr.audit(folder)

    def test_repeated_article_cluster_size_and_acceptance_sign(self):
        vector = {"a": ("j", Fraction(1)), "b": ("j", Fraction(1)), "c": ("k", Fraction(0))}
        row = dict(slot="q", decision="accept", frozen="reject")
        items = [row, row, {**row, "decision": "reject", "frozen": "accept"}]
        n, k, effect, se = tr.paired(items, {"q": vector}, "frozen")
        self.assertEqual((n, k), (3, 2))
        self.assertAlmostEqual(effect, 2 / 9)
        self.assertAlmostEqual(se, 4 / 27)
        self.assertEqual(tr.indicator(dict(decision="rollback", frozen="reject"), "frozen"), 0)
        self.assertEqual(tr.paired([], {}, "frozen"), (0, 0, None, None))

    def test_transfer_overlap(self):
        raw = b"id\nalready_seen\n"
        meta = dict(sha256=tr.sha(raw), panels={"C": ["a", "b", "c"], "D": ["d", "e", "f"]})
        with self.assertRaisesRegex(ValueError, "overlap"):
            tr.articles({"records.csv": raw, "provenance.json": json.dumps(meta)}, {"already_seen"})

    def test_missing_and_nonfinite_contrasts(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "table.csv"
            expected = [{"slot": "q", "effect": 0.0, "se": None}]
            for rows in [expected * 2, [{**expected[0], "se": 0}],
                         [{**expected[0], "effect": "NaN"}], [{**expected[0], "effect": 2e-12}]]:
                write_table(path, rows)
                with self.assertRaises(ValueError):
                    tr.compare_csv(path, expected, ("slot",))

    def test_replay_primary_receipts_then_check_180_transfer_decisions(self):
        with TemporaryDirectory() as folder, patch.object(tr.d, "PREFIX", tr.sha(b"Synthetic\nEvidence:\n")):
            base = Path(folder)
            primary_archive(base)
            # The primary output table cannot supply the checkpoint vectors.
            (base / "decisions.csv").write_bytes(b"deliberately unavailable")
            synthetic_transfer(base)
            result = tr.audit(base)
            self.assertEqual((result["primary_receipts"], result["transfer_receipts"]), (84, 12))
            self.assertEqual((result["decision_rows"], result["contrast_rows"]), (180, 55))
            self.assertEqual(result["transfer_usage"]["known_tokens"], 144)
            self.assertLessEqual(result["max_abs_error"], 1e-12)
            self.assertEqual(result["pooled"][0]["false_reject"], 36)
            self.assertEqual(result["pooled"][4]["accept"], 36)
            self.assertAlmostEqual(result["pooled"][4]["reduction"], known_gain(2025))
            path = base / "transfer/calls/C-pdf-1-1-probe.json"
            path.write_bytes(path.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "transfer receipt digest"):
                tr.archives(base)


if __name__ == "__main__":
    unittest.main()
