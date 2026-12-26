"""Only synthetic receipts and numerical examples. No use of real study outputs."""
import csv
from fractions import Fraction
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.evidence_lab import check_decisions as d


def observation(year, gain, switched):
    return dict(year=year, gain=gain, se=0.25, previous="field", selected="words" if switched else "field")


def trial(action, gain):
    return dict(decision=action, gate=observation(2013, 1, False),
                audit=observation(2014, 1, True), feedback=observation(2015, gain, False))


class DecisionChecks(unittest.TestCase):
    def test_lock_precedes_all_data_access(self):
        with TemporaryDirectory() as root:
            with self.assertRaisesRegex(ValueError, "not locked"):
                d.audit(root)

    def test_paired_losses_and_refitting_by_year(self):
        articles = []
        for year in (2011, 2012, 2013):
            for i in range(4):
                articles.append(dict(id=f"{year}/{i}", year=year, field="a" if i < 2 else "b",
                                     words=5, question=0, colon=0, journal=str(i % 2), pdf=i // 2))
        result = d.Replay({"A": articles}).compare(("A", "pdf", 1), 2013, d.exact.START,
                                                  {**d.exact.START, "prior": 2})
        self.assertEqual(result["selected"], "field")
        self.assertEqual(result["reference_loss"], float(Fraction(6, 13) ** 2))
        self.assertEqual(result["candidate_loss"], 1 / 16)
        self.assertAlmostEqual(result["gain"], float(Fraction(6, 13) ** 2 - Fraction(1, 16)), places=14)
        self.assertEqual(result["se"], 0)
        self.assertEqual(result["gain"], result["worst_drop"])

    def test_signal_and_decision_boundaries(self):
        start = d.initial()
        zero = observation(2013, 1e-12, False)
        positive = observation(2014, 0.2, False)
        self.assertEqual(d.decide(start, d.exact.START, zero, positive), "reject")
        self.assertEqual(d.decide(start, d.exact.START, positive, zero), "rollback")
        self.assertEqual(d.decide(start, d.exact.START, positive, positive), "accept")
        self.assertEqual(d.decide(start, {"threshold": 2}, positive, positive), "reject")
        positive_offsets = {"gate": [0.1] * 3, "audit": [0.1] * 3}
        self.assertEqual(d.decide(positive_offsets, d.exact.START, zero, zero), "rollback")
        self.assertEqual(d.signal(zero), 0)
        self.assertEqual(d.clip(1), 0.35)
        self.assertEqual(d.clip(-2), -0.35)
        with self.assertRaises(ValueError):
            d.signal(dict(gain=float("nan"), se=0))

    def test_delayed_outcome_categories(self):
        for action, loss, expected in (
            ("failed", 0.0, "failed"), ("accept", 0.1, "correct"),
            ("accept", -0.1, "false_accept"), ("reject", 0.1, "false_reject"),
            ("rollback", 0.1, "false_rollback"), ("reject", -0.1, "correct"),
            ("rollback", -0.1, "correct"), ("accept", -1e-12, "tie"),
        ):
            self.assertEqual(d.classify(action, observation(2015, loss, False)), expected)

    def test_batch_weights_stage_routing_and_maturity(self):
        before = d.initial()
        batch = [trial("accept", -0.25), trial("reject", 0.25), trial("rollback", 0),
                 trial("failed", 0)]
        after = d.advance(before, batch, 2016)
        weight = 0.25 / (0.5 + 1e-12) / 24
        for stage, expected in (("gate", (weight, weight, 0)), ("audit", (-weight, 0, -weight))):
            for actual, want in zip(after[stage], expected):
                self.assertAlmostEqual(actual, want, places=14)
        self.assertEqual(before, d.initial())
        self.assertEqual(after, d.advance(before, reversed(batch), 2016))
        self.assertEqual(d.advance(after, [trial("failed", -1)] * 4, 2016), after)
        with self.assertRaisesRegex(ValueError, "Premature"):
            d.advance(before, batch, 2015)

    def test_table_rejects_tampering(self):
        row = dict(decision="accept", reason="accept", mistake="correct", state_before=d.initial(),
                   state_after=d.initial(), gate_gain=0.02, audit_gain=0.03, feedback_gain=0.1,
                   active_gain=0.2, proposal_gain=0.2)
        with TemporaryDirectory() as root:
            path = Path(root) / "decisions.csv"
            for update in ({}, {"mistake": "tie"}, {"state_after": {"gate": [0, 1, 0], "audit": [0, 0, 0]}},
                           {"active_gain": 0.20000000001}, {"proposal_gain": "nan"}):
                case = {**row, **update}
                with path.open("w", encoding="utf8", newline="") as stream:
                    writer = csv.DictWriter(stream, fieldnames=["slot", *case])
                    writer.writeheader()
                    writer.writerow({"slot": "sample", **{k: json.dumps(v) if isinstance(v, dict) else v
                                                         for k, v in case.items()}})
                if update:
                    with self.assertRaises(ValueError):
                        d.check_table(path, {"sample": row})
                else:
                    self.assertEqual(max(d.check_table(path, {"sample": row}).values()), 0)

    def test_aggregate_repeats_and_direction(self):
        data = {p: [dict(id=p, year=2025, journal=p)] for p in "AB"}
        scores = {}
        for panel in "AB":
            for target in ("pdf", "cited"):
                for draw in (1, 2, 3):
                    task = panel, target, draw
                    for g in (1, 2, 3, 4):
                        scores[task, "learning", g] = {panel: Fraction(0)}
                        scores[task, "frozen", g] = {panel: Fraction(g - 1 if panel == "A" else 0, 8)}
        result = d.heldout_effects(scores, data)
        self.assertEqual(result["G4-G2"], dict(n=2, journals=2, gain=1/8, se=1/8))
        self.assertEqual(result["G4"]["gain"], 3/16)

    def test_sealed_synthetic_primary_archive(self):
        """The feedback year inverts the field association, inducing a false rejection."""
        from unittest.mock import patch
        with TemporaryDirectory() as root, patch.object(d, "PREFIX", d.sha(b"Synthetic\nEvidence:\n")):
            base = Path(root)
            synthetic(base)
            result = d.audit(base)
            self.assertEqual(result["slots"], 84)
            self.assertEqual(result["decisions"], {"failed": 75, "reject": 9})
            self.assertEqual(result["feedback"]["false_reject"], 9)
            self.assertEqual(result["usage"]["all"], dict(calls=84, known_tokens=60 * 15, unknown_usage=24))
            self.assertEqual(result["frozen_minus_learning_2025"]["G4"]["gain"], 0)
            self.assertLessEqual(result["max_abs_error"], 1e-12)
            path = base / "calls/A-pdf-1-1-shared.json"
            row = d.loads(path.read_bytes())
            row["total_tokens"] += 1
            path.write_text(json.dumps(row), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "receipt digest"):
                d.locked_inputs(base)
            with self.assertRaisesRegex(ValueError, "token sum"):
                d.receipt(row["id"], row)


def gains(year):
    """Analytical field predictor versus a constant for a rare inverted year."""
    years = year - 2012
    inverted = int(year - 2 >= 2015)
    p = Fraction(years + inverted, 3 * years)
    outcome = (1, 1, 0) if year == 2015 else (0, 0, 1)
    hits = (inverted, inverted, years - inverted)
    rates = [(count * 100 + 24 * p) / (years * 100 + 24) for count in hits]
    return float(sum((r - y)**2 - (p - y)**2 for r, y in zip(rates, outcome)) / 3)


def synthetic(base):
    """Seal a synthetic 9,000-record archive without executing the service or a model."""
    def store(path, obj):
        raw = json.dumps(obj, sort_keys=True).encode()
        path.write_bytes(raw)
        return d.sha(raw)

    groups = {p: [p + str(j) for j in range(3)] for p in "AB"}
    (base / "PROTOCOL.md").write_text("Synthetic data only", encoding="utf8")
    with (base / "records.csv").open("w", newline="", encoding="utf8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow("id panel year field journal words question colon pdf cited".split())
        for p, fields in groups.items():
            for year in range(2011, 2026):
                for j, field in enumerate(fields):
                    label = int((j == 2) != (year == 2015))
                    for i in range(100):
                        writer.writerow([f"{year}-{field}-{i}", p, year, field, f"j{i}", 5, 0, 0, label, label])
    store(base / "provenance.json", dict(rows=9000, panels=groups, sha256=d.sha((base / "records.csv").read_bytes())))
    paths = [*d.CODE, base / "PROTOCOL.md", base / "records.csv", base / "provenance.json"]
    order = list(d.schedule())
    plan = dict(order=order, schedule=d.YEARS, requested=d.prior.MODEL, effort="ultra", probes=4, timeout=360,
                inputs={p.name: d.sha(p.read_bytes().replace(b"\r\n", b"\n")) for p in paths})
    lock = dict(plan=store(base / "dispatch.json", plan), attempts={})
    (base / "calls").mkdir()
    decisions = []
    founder = d.exact.START
    candidate = {**founder, "partitions": ["words", "colon", "question", "colon+words"]}
    offset = 0.25 * gains(2015) / (gains(2015) + 1e-12)
    updated = {"gate": [offset, 0, offset], "audit": [0, 0, 0]}
    paths = {}
    for slot in order:
        p, task, draw, g, arm = slot.split("-")
        g = int(g)
        gate, audit, feedback = d.YEARS[g - 1]
        history = paths.get((p, task, draw, arm), [])
        years = gate - 2011
        inverted = int(gate > 2015)
        overall = dict(n=300 * years, positive=100 * (years + inverted))
        length = dict(n=0, positive=0)
        summary = dict(overall=overall, title_word_median=5, longer_titles=length,
                       question={"0": overall}, colon={"0": overall},
                       year={str(y): dict(n=300, positive=200 if y == 2015 else 100) for y in range(2011, gate)},
                       field={field: dict(n=100 * years, positive=100 * (years-inverted if j == 2 else inverted))
                              for j, field in enumerate(groups[p])})
        evidence = dict(active=founder, past_trials=history, summary=summary, generation=g,
                        flag_at_retrieval=d.FLAGS[task], emphasis=d.FOCUS[int(draw)])
        prompt = "Synthetic\nEvidence:\n" + json.dumps(evidence)
        row = dict(id=slot, prompt=prompt, prompt_sha256=d.sha(prompt.encode()), requested=d.prior.MODEL,
                   effort="ultra", started="2025-01-01T00:00:00Z", finished="2025-01-01T00:00:01Z")
        valid = (p, task) != ("B", "cited") and g == 1
        spec = candidate if (p, task) != ("B", "cited") and g in (1, 3) else founder
        if g == 4:
            row.update(error="timeout", raw=None, total_tokens=None)
        else:
            raw = json.dumps(dict(hypothesis="Illustration.", rationale="Synthetic.", falsifier="Synthetic.",
                                  program=json.dumps(spec)))
            row.update(raw=raw, answer_sha256=d.sha(raw.encode()), total_tokens=15, input_tokens=11, output_tokens=4)
        lock["attempts"][slot] = store(base / "calls" / (slot + ".json"), row)
        outcome = dict(year=feedback, gain=gains(feedback) if valid else 0, se=0, n=300, journals=100,
                       worst_drop=gains(feedback) if valid else 0, fragile_clusters=0 if valid else 100,
                       previous="field", selected="constant" if valid else "field")
        decision = "reject" if valid else "failed"
        mistake = "false_reject" if valid else "failed"
        if g < 4:
            trial = dict(decision=decision, hypothesis="Illustration.", proposed=spec,
                         mistake=mistake, feedback=outcome)
            for branch in (("learning", "frozen") if g == 1 else (arm,)):
                paths[p, task, draw, branch] = [*history, trial]
        decisions.append(dict(slot=slot, decision=decision, mistake=mistake,
                              reason="reject" if valid else "timeout" if g == 4 else "repeated_policy",
                              gate_gain=gains(gate) if valid else 0, audit_gain=gains(audit) if valid else 0,
                              feedback_gain=outcome["gain"], active_gain=0, proposal_gain=gains(2025) if valid else 0,
                              state_before=json.dumps(updated if arm == "learning" else d.initial()),
                              state_after=json.dumps(updated if arm != "frozen" else d.initial())))
    store(base / "locked.json", lock)
    with (base / "decisions.csv").open("w", newline="", encoding="utf8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(decisions[0]))
        writer.writeheader()
        writer.writerows(decisions)


if __name__ == "__main__":
    unittest.main()
