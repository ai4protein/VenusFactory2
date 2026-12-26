"""The lift due to selection can offset, or erase, a proposal's return."""
from copy import deepcopy

import pytest
from scripts.evidence_lab.edits_sibling import decompose


def outcomes():
    choices = ["A", "A", "R", "W", "R", "W", "failed", "A"]
    first = [[0, 0] for _ in choices]
    next_ = [[1, 4], [-1, -3], [8, -1], [6, -2], [3, -5], [1, -4], [0, 0], [2, -2]]
    actual = [deepcopy(y if a == "A" else x)
              for a, x, y in zip(choices, first, next_, strict=True)]
    return choices, first, next_, actual


def test_selection_effects():
    r = decompose(*outcomes(), 1)
    assert (r["proposed"], r["saved"], r["forgone"], r["retained"]) == (7, 5, 11, 1)
    assert r["denominator"] == 8*2*4*48
    assert r["by_action"]["failed"] == r["by_action"]["tied_A"] == 1
    assert r["by_action"]["accepted_loss"] == 4
    assert r["by_action"]["refused_gain"] == 7
    assert r["by_action"]["withdrew_gain"] == 4


@pytest.mark.parametrize("index,row,error", [
    (2, 6, "Unscored failure"), (3, 3, "Installation mismatch"), (3, 1, "Installation mismatch"),
])
def test_credit_cannot_move(index, row, error):
    values = outcomes()
    values[index][row][0] += 1
    with pytest.raises(ValueError, match=error):
        decompose(*values, 1)
