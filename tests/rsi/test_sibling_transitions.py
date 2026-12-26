"""Changing a terminal error need not pay for the preceding trial."""
import numpy as np
import pytest
from scripts.evidence_lab.reproduce_sibling import changes, transitions


def test_net_correction_and_trial_harm():
    rows = np.zeros((1, 5, 7), dtype=np.int64)
    # R->A loses despite terminal correction. W->A corrects withdrawal.
    # A->R is a harmful refusal. A->W avoids harm. R->W enters a tied trial.
    rows[0, :, 3] = [-10, 1, 4, 0, 6]
    rows[0, :, 5] = [2, 3, 1, -8, 0]
    old = np.array([[[0, 1, 2, 2, 0]]], dtype=np.int64)
    new = np.array([[[2, 2, 0, 1, 1]]], dtype=np.int64)
    d = changes(rows, old, new, 10)
    assert d["denominator"] == 200
    assert d["change"] == -8+3-5+8+6
    assert d["by_path"] == [4]
    t = d["pairs"]
    assert t["RA"]["corrected"] == t["RA"]["harmed"] == 1
    assert (t["RA"]["trial"], t["RA"]["terminal"], t["RA"]["loss"]) == (-10, 2, 8)
    assert t["WA"]["credit"] == 3 and t["WA"]["corrected"] == 1
    assert t["AR"]["introduced"] == 1 and t["AR"]["loss"] == 5
    assert t["AW"]["corrected"] == 1 and t["AW"]["credit"] == 8
    assert t["RW"]["tied"] == 1 and t["RW"]["improved"] == 1


def test_unchanged_refusals_and_withdrawals():
    rows = np.ones((1, 3, 7), dtype=np.int64)
    old = np.tile(np.arange(3, dtype=np.int64), (2, 1, 1))
    report = changes(rows, old, old, 5)
    assert report["by_path"] == [0, 0]
    assert report["pairs"]["RR"]["still_wrong"] == 2
    assert report["pairs"]["WW"]["still_wrong"] == 2
    assert report["pairs"]["AA"]["still_wrong"] == 0


def test_transition_detects_disagreement():
    rule = {"trial": [0]*6, "keep": [0]*7}
    ledger = {"histories": {f"{p}-true": [{"retained": rule}]*5 for p in range(1,13)}}
    rows = np.ones((2, 48, 7), dtype=np.int64)
    diag = {str(g): {"mistakes": [1152, 0, 0]} for g in range(1,6)}
    cells = {f"true_retained_{g}": [[0, 0] for _ in range(12)] for g in range(1,6)}
    rec = dict(unit=1, packets_by_rule=cells, diagnostics=diag)
    assert len(transitions(ledger, rows, rec, "true")) == 4
    diag["2"]["mistakes"][0] -= 1
    with pytest.raises(ValueError, match="Terminal errors"):
        transitions(ledger, rows, rec, "true")
    cells["true_retained_2"][0][0] += 1
    with pytest.raises(ValueError, match="Transition return"):
        transitions(ledger, rows, rec, "true")
