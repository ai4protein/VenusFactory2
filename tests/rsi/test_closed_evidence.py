"""All fixtures here are synthetic. The reader operates on results alone."""

import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "audit_closed_evidence", Path(__file__).resolve().parents[2] / "scripts/rsi/evaluation/audit_closed_evidence.py"
)
reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)
audit, compare = reader.audit, reader.compare
summarize_history, summarize_scores = reader.summarize_history, reader.summarize_scores


def _history():
    unit = {
        "arm": "recent",
        "develop_cycles": [
            {"index": 0, "requests": 0, "allocated_targets": ["x"]},
            {"index": 1, "requests": 2, "allocated_targets": ["y"], "source_hashes": [], "history_exposed": False},
            {
                "index": 2,
                "requests": 2,
                "allocated_targets": ["x", "y"],
                "source_hashes": ["a"],
                "history_exposed": True,
            },
        ],
    }
    arms = {
        "recent": {
            "units": 1,
            "exposed_cycles": 1,
            "new_recipient_occurrences": 1,
            "previously_seen_recipient_occurrences": 1,
        }
    }
    return {"status": "passed", "studies": {"example": {"units": {"u": unit}, "arms": arms}}}


def _report():
    row = {
        "task_id": "A",
        "batch_id": "b",
        "study": "s",
        "evaluation_status": "scored",
        "verified_callable": True,
        "entry_id": "entry",
        "final_metrics": {"mse": 4.0, "rmse": 2.0, "training_mean_mse": 9.0},
        "controls": {
            "outcomes": [
                {"method": "baseline", "status": "completed", "metrics": {"rmse": 3.0}},
                {"method": "other", "status": "completed", "metrics": {"rmse": 1.0}},
                {"method": "missing", "status": "unsupported"},
            ]
        },
    }
    missing = dict(
        row,
        task_id="B",
        evaluation_status="no_published_model",
        verified_callable=False,
        entry_id=None,
        final_metrics=None,
    )
    return {
        "status": "completed",
        "allocated": 2,
        "assessed": 2,
        "verified_callable": 1,
        "future_scored": 1,
        "without_scored_model": 1,
        "original_campaign_status": "failed",
        "batches": [{"batch_id": "b", "original_goal_status": "budget_exhausted", "rows": [row, missing]}],
    }


def test_missing_retained_and_best_control_differs_from_mean():
    result = summarize_scores(_report())
    counts = result["groups"]["total"]
    assert result["original_campaign_status"] == "failed"
    assert counts["allocated"] == 2 and counts["missing"] == counts["positive"] == counts["loss"] == 1
    assert counts["control_fits"] == 4 and counts["unavailable_controls"] == 2
    assert result["paired_comparators"] == {"baseline": {"win": 1}, "other": {"loss": 1}}


def test_tolerance_and_invalid_metrics():
    assert compare(10 - 5e-12, 10) == "tie"
    assert compare(0, 0.0001) == "win"
    for value in (-1, float("nan"), float("inf"), True, None):
        with pytest.raises(ValueError):
            compare(value, 1)


@pytest.mark.parametrize("change", ["duplicate", "hidden", "unverified", "subset"])
def test_reject_inconsistent_denominators(change):
    report = _report()
    rows = report["batches"][0]["rows"]
    if change == "duplicate":
        rows[1]["task_id"] = "A"
    elif change == "hidden":
        rows[1]["final_metrics"] = rows[0]["final_metrics"]
    elif change == "unverified":
        rows[0]["verified_callable"] = False
    else:
        rows.pop()
    with pytest.raises(ValueError):
        summarize_scores(report)


def test_no_request_cannot_turn_a_new_recipient_into_a_repeat():
    assert summarize_history(_history())["total"] == {"units": 1, "exposed_cycles": 1, "new": 1, "repeated": 1}


@pytest.mark.parametrize(
    "change",
    [{"index": 1}, {"allocated_targets": ["x", "x"]}, {"history_exposed": False}, {"allocated_targets": ["y"]}],
)
def test_reject_bad_exposure_histories(change):
    hist = _history()
    hist["studies"]["example"]["units"]["u"]["develop_cycles"][-1].update(change)
    with pytest.raises(ValueError):
        summarize_history(hist)


def test_replay_requires_distinct_matching_files(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.write_bytes(b"{}")
    b.write_bytes(b"[]")
    with pytest.raises(ValueError, match="separate"):
        audit(a, a, a)
    with pytest.raises(ValueError, match="differ"):
        audit(a, b, a)
