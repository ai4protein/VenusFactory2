"""Paired arithmetic and regression checks for the fixed 56-slot study."""
import csv
from itertools import combinations
from statistics import fmean
from types import SimpleNamespace

import pytest

from scripts.evidence_lab import proposal_shift as shift


def test_repeated_articles_are_collapsed_before_clustering():
    held = [SimpleNamespace(id=i, journal=j) for i, j in enumerate("aab")]
    result = shift.pooled([(held, [2, 0, 1]), (held, [0, 2, -1])])
    assert result["n"] == 3 and result["journals"] == 2
    assert result["gain"] == pytest.approx(2 / 3)
    assert result["se"] == pytest.approx(4 / 9)
    assert (result["minimum"], result["maximum"]) == (0, 1)
    with pytest.raises(ValueError, match="Unbalanced"):
        shift.pooled([(held, [2, 0, 1]), (held[:-1], [0, 2])])


def test_order_average_splits_an_interaction():
    losses = {}
    for k in range(4):
        for subset in combinations(shift.FEATURES, k):
            amount = 1 if "partition" in subset else 0
            if {"cutoff", "smoothing"} <= set(subset):
                amount += 4
            losses[frozenset(subset)] = (10 - amount, 4 + amount)
    assert shift.allocate(losses) == {"partition": (1, -1), "cutoff": (2, -2), "smoothing": (2, -2)}


def test_unlocked_study_is_not_scored(tmp_path):
    with pytest.raises(ValueError, match="not locked"):
        shift.analyze(tmp_path)


@pytest.fixture(scope="module")
def results():
    rows = shift.analyze()
    with (shift.BASE / "proposal_shift.csv").open(encoding="utf8") as f:
        saved = list(csv.DictReader(f))
    assert len(rows) == len(saved) == 45
    for expected, got in zip(rows, saved, strict=True):
        assert set(expected) == set(got)
        for k, v in expected.items():
            if isinstance(v, float):
                assert float(got[k]) == pytest.approx(v, abs=1e-12)
            else:
                assert got[k] == str(v)
    return {(r["section"], r["draw"], r["arm"]): r for r in rows}


def test_both_decompositions_close_and_parent_is_unchanged(results):
    for row in results.values():
        actual = row["shift"]
        for total in (row["g3"] - row["g2"], row["switched"] + row["unchanged"],
                      row["parent"] + sum(row[k] for k in shift.FEATURES)):
            assert total == pytest.approx(actual, abs=1e-12)
        assert row["parent"] == 0


def test_task_weights_direction_and_sensitivity(results):
    overall = results["all", "pooled", "difference"]
    assert overall["n"] == 600 and overall["journals"] == 348 and overall["pairs"] == 8
    assert overall["switched_paths"] == 5
    assert overall["shift"] == pytest.approx(-0.0009249970756175283, abs=1e-12)
    assert overall["shift_se"] == pytest.approx(0.0006239018120994287, abs=1e-12)
    assert overall["omit_journal_max"] < 0
    for section in shift.SECTIONS:
        paired = results[section, "pooled", "difference"]
        for key in shift.MEASURES:
            contrast = results[section, "pooled", "visible"][key] - results[section, "pooled", "masked"][key]
            assert contrast == pytest.approx(paired[key], abs=1e-12)
    for key in shift.MEASURES:
        pooled = fmean(results[s, "pooled", "difference"][key] for s in shift.SECTIONS[1:5])
        assert pooled == pytest.approx(overall[key], abs=1e-12)
