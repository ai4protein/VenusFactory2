"""Directed comparisons must preserve ties and balance gains without new observations."""
import csv
import io

import pytest

from scripts.evidence_lab import challenge


def test_challenge_has_its_own_lock(tmp_path):
    with pytest.raises((FileNotFoundError, ValueError)):
        challenge.run(tmp_path)


def test_paired_directions_preserve_the_number_of_articles():
    out = challenge.tables()
    for k, value in out.items():
        assert value == (challenge.exp.BASE / "challenge" / k).read_text(encoding="utf8")
    records = list(csv.DictReader(io.StringIO(out["decisions.csv"])))
    assert len(records) == 720
    pairs = {(r["task"], r["parent"], r["candidate"], r["learner"], r["generation"]): r for r in records}
    assert len(pairs) == len(records)
    for (t, i, j, d, g), r in pairs.items():
        assert i != j
        reverse = pairs[t, j, i, d, g]
        for key in ("gate_gain", "audit_gain", "feedback_gain"):
            assert float(r[key]) == pytest.approx(-float(reverse[key]), abs=1e-15)
    totals = [r for r in csv.DictReader(io.StringIO(out["contrasts.csv"])) if r["section"] == "all"]
    assert [int(r["generation"]) for r in totals] == list(range(5))
    assert all(int(r["articles"]) == 600 and int(r["valid"]) == 144 for r in totals)
    for r in totals:
        assert float(r["reduction"]) == pytest.approx(float(totals[0]["regret"]) - float(r["regret"]), abs=1e-12)
    assert len(list(csv.DictReader(io.StringIO(out["usage.csv"])))) == 12
