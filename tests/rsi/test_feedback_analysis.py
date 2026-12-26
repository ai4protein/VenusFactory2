from collections import Counter
import csv
import io
import json

import pytest

from scripts.evidence_lab import analyze_feedback as report
from scripts.evidence_lab import independent_feedback as audit
from scripts.evidence_lab import run_feedback as runner


def test_repeated_pmids_do_not_inflate_sample_size():
    rows = [report.engine.Article(str(i), 2025, "A", f"j{i}", 5, 0, 0, 0) for i in range(3)]
    s = report.combine([(rows, [1, 2, 3]), (rows, [1, 2, 3])])
    assert s == report.engine.estimate(rows, [1, 2, 3])
    with pytest.raises(ValueError, match="Unbalanced"):
        report.combine([(rows, [1, 2, 3]), (rows[1:], [1, 2])])


def test_policy_contrast_rewards_preventing_an_actual_loss():
    held = [report.engine.Article(str(i), 2025, "A", f"j{i % 5}", 4, 0, 0, 1) for i in range(300)]
    decisions = [dict(slot="a", decision="rollback", previous_rule="accept"),
                 dict(slot="b", decision="accept", previous_rule="accept"),
                 dict(slot="c", decision="failed", previous_rule="failed")]
    metrics = list(report.policy_contrasts(decisions, {"a": (held, [-0.03]*300), "b": (held, [0.02]*300)}))
    assert metrics[0]["adaptive_gain"] == pytest.approx(0.015)
    assert metrics[0]["valid_slots"] == 2 and metrics[0]["switches"] == 1
    assert metrics[-1]["adaptive_gain"] == pytest.approx(0.01)


def test_treated_minus_control_is_gain_not_loss():
    rows = [report.engine.Article(str(i), 2025, "A", f"j{i}", 2, 0, 1, 1) for i in range(3)]
    v = {(task, arm, g): (rows, [0.2 if arm == "visible" and g == 4 else 0.1]*3)
         for task in runner.SERIES for arm in ("visible", "masked") for g in (2, 4)}
    assert report.contrast(v, "all", 4, 1, subtract=2)["gain"] == pytest.approx(0.1)


def test_costs_remain_unknown_without_receipts():
    receipts = [{"arm": "shared" if g == 1 else a, "status": "failed", "total_tokens": None,
                 "input_tokens": None, "output_tokens": None, "reasoning_output_tokens": None,
                 "reconnections": None, "cost_usd": None} for g in range(1, 5) for t, a in runner.jobs(g)]
    account = report.budget(receipts)
    assert account["all"]["missing_tokens"] == account["all"]["failures"] == 56
    assert account["all"]["total_tokens"] is None


def test_frozen_results_match_all_receipts():
    results, estimates, policies = report.score(runner.BASE)
    for name, text in results.items():
        assert text == (runner.BASE / name).read_text(encoding="utf-8")
    recorded = list(csv.DictReader(io.StringIO(results["decisions.csv"])))
    assert Counter(r["arm"] for r in recorded) == {"shared": 8, "masked": 24, "visible": 24}
    assert sum(r["count"] for r in policies if r["policy"] == "adaptive" and r["action"] != "all") == 56
    assert {r["n"] for r in estimates if r["section"] == "all"} == {600}
    assert {r["active_difference"] for r in estimates if r["checkpoint"] == "1"} == {0}
    independently = audit.audit()
    assert independently["slots"] == 56 and independently["max_abs_error"] <= 1e-12
    usage = json.loads(results["accounting.json"])
    assert independently["known_tokens"] == usage["all"]["total_tokens"]
