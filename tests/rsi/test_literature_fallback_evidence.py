"""Replay archived title-screening decisions and point estimates without provider calls."""

import csv
import json
from collections import Counter
from pathlib import Path
from statistics import fmean

import pytest

from agent.scientist.literature_fallback.expression import decide

ARCHIVE = Path(__file__).resolve().parents[2] / "docs/rsi/codex-fallback"
INPUTS = "initial initial_se revised revised_se gate_gain gate_se audit_gain audit_se".split()
TOPICS = ("stability", "dynamics", "interactions")
RULES = {"keep", "revert", "audit_negative", "v5", "codex", "codex_2", "router_2"}
TOL = 1e-12


def read_json(name):
    return json.loads((ARCHIVE / name).read_text(encoding="utf-8"))


def read_rows(name):
    with (ARCHIVE / name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def indexed(name):
    rows = read_rows(name)
    records = {(int(r["seed"]), int(r["generation"])): r for r in rows}
    assert len(records) == len(rows)
    return records


def test_usage_counts_failed_attempts_and_preserves_unknown_values():
    rows = read_rows("tokens.csv")
    assert len(rows) == 8
    calls = {(r["round"], r["route"], r["stage"]): r for r in rows}
    assert len(calls) == 8
    failed = {key: r["error"] for key, r in calls.items() if r["status"] == "failed"}
    assert failed == {("1", "configured", "idea"): "http_404", ("1", "router", "idea"): "missing_or_oversize"}
    assert calls["1", "router", "idea"]["finish_reason"] == "length"
    assert calls["1", "router", "idea"]["total_tokens"] == "1680"
    fields = (
        "input_tokens",
        "cached_input_tokens",
        "output_tokens",
        "reasoning_output_tokens",
        "total_tokens",
        "cost_usd",
    )
    for row in rows:
        if row["route"] == "configured":
            assert all(row[k] == "" for k in fields)
            continue
        assert int(row["total_tokens"]) == int(row["input_tokens"]) + int(row["output_tokens"])
        assert 0 <= int(row["reasoning_output_tokens"]) <= int(row["output_tokens"])
        assert row["cached_input_tokens"] == "0"
        if row["route"] == "codex":
            assert row["actual_model"] == row["cost_usd"] == ""

    usage = read_json("usage.json")
    for name, routes in (
        ("codex", {"codex"}),
        ("free", {"configured", "router"}),
        ("all", {"codex", "configured", "router"}),
    ):
        group = [r for r in rows if r["route"] in routes]
        expected = {
            "attempts": len(group),
            "successful": sum(r["status"] == "ok" for r in group),
            "seconds": round(sum(float(r["seconds"]) for r in group), 3),
        }
        for field in fields:
            known = [float(r[field]) for r in group if r[field] != ""]
            expected[field] = {"reported_sum": sum(known) if known else None, "unknown": len(group) - len(known)}
        assert usage[name] == expected
    assert usage["all"]["total_tokens"] == {"reported_sum": 73891, "unknown": 1}
    assert usage["all"]["cost_usd"] == {"reported_sum": 0, "unknown": 5}
    assert usage["all"]["successful"] == 6


def test_gate_history_includes_seeds_with_no_admissions():
    decisions = indexed("decisions.csv")
    events = indexed("all-events.csv")
    assert decisions.keys() == {(s, g) for s in range(48, 240) for g in range(1, 5)}
    assert events.keys() == {key for key, row in decisions.items() if row["passed"] == "True"}
    assert len(events) == 75
    assert Counter(row["reason"] for row in decisions.values()) == {
        "unchanged": 547,
        "insufficient_margin": 146,
        "positive_margin": 75,
    }
    entirely_rejected = 0
    for seed in range(48, 240):
        parent = 0
        admissions = 0
        for g in range(1, 5):
            row = decisions[seed, g]
            assert int(row["parent"]) == parent
            positive = round(float(row["initial"]) - float(row["initial_se"]), 10) > 0
            admitted = row["reason"] != "unchanged" and positive
            assert row["passed"] == str(admitted)
            if not admitted:
                assert row["action"] == "reject"
                assert all(row[k] == "" for k in ("keep", "revert", "audit_negative", "v5", "codex"))
                continue
            admissions += 1
            assert row["reason"] == "positive_margin"
            rollback = round(float(row["revised"]), 10) < 0
            assert row["action"] == ("rollback" if rollback else "accept")
            if not rollback:
                parent = g
        entirely_rejected += admissions == 0
    assert entirely_rejected == 140


def test_replay_each_candidate_from_pre_outcome_fields():
    candidates = read_json("candidates.json")
    assert candidates.keys() == {"codex", "codex_2", "router_2"}
    decisions = indexed("decisions.csv")
    counts = Counter()
    for key, event in indexed("all-events.csv").items():
        row = decisions[key]
        inputs = {field: float(row[field]) for field in INPUTS}
        flags = {name: decide(rule["expr"], inputs) for name, rule in candidates.items()}
        flags.update(
            keep=False, revert=True, audit_negative=inputs["audit_gain"] < 0, v5=round(inputs["revised"], 10) < 0
        )
        for name, flag in flags.items():
            assert event[name] == str(flag), (key, name)
            if name in row:
                assert row[name] == str(flag), (key, name)
            counts[name] += flag
    assert dict(counts) == {
        "codex": 0,
        "codex_2": 15,
        "router_2": 0,
        "keep": 0,
        "revert": 75,
        "audit_negative": 36,
        "v5": 0,
    }


def test_paired_differences_reproduce_topic_and_macro_estimates():
    events = read_rows("all-events.csv")
    comparison = read_json("comparison.json")
    assert comparison["events"] == len(events) == 75
    assert comparison["triggered_seeds"] == len({r["seed"] for r in events}) == 52
    assert comparison["by_topic"].keys() == {*TOPICS, "macro"}
    for row in events:
        assert float(row["macro"]) == pytest.approx(fmean(float(row[t]) for t in TOPICS), abs=TOL)

    for topic, summaries in comparison["by_topic"].items():
        assert summaries.keys() == RULES
        for rule, result in summaries.items():
            selected = [r for r in events if r[rule] == "True"]
            gains = [float(r[topic]) for r in selected]
            # Denominator includes every admitted proposal, even if the rule never fires.
            relative = fmean(float(r[topic]) * ((r[rule] == "True") - (r["v5"] == "True")) for r in events)
            assert result["gain"] == pytest.approx(sum(gains) / len(events), abs=TOL)
            assert result["vs_v5"] == pytest.approx(relative, abs=TOL)
            assert result["rollbacks"] == len(selected)
            assert result["triggered_seeds"] == len({r["seed"] for r in selected})
            assert result["helpful"] == sum(x > TOL for x in gains)
            assert result["harmful"] == sum(x < -TOL for x in gains)
            assert result["neutral"] == sum(abs(x) <= TOL for x in gains)
            assert result["missed"] == sum(r[rule] == "False" and float(r[topic]) > TOL for r in events)
    assert comparison["by_topic"]["macro"]["codex_2"]["vs_v5"] < 0
