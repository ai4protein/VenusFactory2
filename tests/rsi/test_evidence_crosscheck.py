"""Independent arithmetic checks. The original model archives are optional and remain local."""
from fractions import Fraction

import pytest

from scripts.evidence_lab import crosscheck


def test_two_cohorts_reproduce_frozen_tables():
    report = crosscheck.verify()
    assert report["zip"] == "not checked"
    assert report["holdout"]["rows"] == 64
    assert report["discarded"]["rows"] == 4
    assert report["decisions"] == {
        "review_indexing": ["accept", "accept", "accept"],
        "open_access": ["reject", "accept", "reject"],
    }


def test_unequal_journal_sizes():
    sample = [{"id": i, "journal": j} for i, j in enumerate("aab")]
    reference = {0: Fraction(1), 1: Fraction(1), 2: Fraction(0)}
    candidate = {i: Fraction(0) for i in range(3)}
    result = crosscheck.paired(sample, reference, candidate)
    assert result == {"n": 3, "journals": 2, "gain": 2 / 3, "se": 4 / 9}


@pytest.mark.parametrize("value", [0.5001, float("nan"), float("inf"), "0.5"])
def test_invalid_or_modified_predictions_fail(value):
    with pytest.raises(ValueError, match="G1/0/candidate"):
        crosscheck.compare({"G1": [{"candidate": 0.5}]}, {"G1": [{"candidate": value}]}, "predictions")


def test_duplicate_table_row_is_not_overwritten(tmp_path):
    path = tmp_path / "holdout.csv"
    path.write_text("checkpoint,gain\n1,0.05\n1,0.05\n", encoding="utf8")
    with pytest.raises(ValueError, match="Repeated row"):
        crosscheck.table(path, ("checkpoint",))
