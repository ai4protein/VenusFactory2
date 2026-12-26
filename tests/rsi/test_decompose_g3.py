"""Tests of retrospective contrasts on archived publication metadata."""
from fractions import Fraction
import csv
import json

import pytest

from scripts.evidence_lab import decompose_g3 as d


@pytest.fixture(scope="module")
def result():
    return d.diagnose()


def test_interaction_allocated_equally_with_unchanged_fields_zero():
    tables = {frozenset(fields): {"a": Fraction(v), "b": Fraction(-2 * v)}
              for fields, v in [((), 0), (("partitions",), 2), (("prior",), 3), (("prior", "partitions"), 9)]}
    shares = d.shapley(tables, ["partitions", "prior"])
    assert shares["partitions"] == {"a": 4, "b": -8}
    assert shares["prior"] == {"a": 5, "b": -10}
    assert all(not any(shares[k].values()) for k in ("threshold", "risk", "quantile"))


def test_unequal_cluster_sizes_and_tie_handling():
    rows = [{"id": i, "journal": j} for i, j in enumerate("aabc")]
    result = d.leverage(rows, {0: Fraction(2), 1: Fraction(1), 2: Fraction(-1), 3: Fraction(-1)})
    assert result["minimum"] == -1 and result["maximum"] == 2 / 3
    assert result["sign_reversals"] == 1
    tied = d.leverage(rows, {i: Fraction(0) for i in range(4)})
    assert tied["sign_reversals"] == 0 and tied["at_or_below_floor"] == 3
    assert tied["top_five_absolute_share"] is None


def test_active_and_rejected_contrasts_reproduce_archived_values(result):
    holdout = d.cc.table(d.cc.REPORT / "holdout.csv", ("topic", "cohort", "field", "checkpoint"))
    discarded = d.cc.table(d.cc.REPORT / "discarded.csv", ("topic", "cohort", "G"))
    for series in ("open_access", "review_indexing"):
        for cohort in ("original", "external"):
            panel = result["series"][series]["phases"][cohort]
            fixed = holdout[series, cohort, "all", "3"]
            assert panel["active_vs_G2"]["gain"] == pytest.approx(fixed["adjacent"], abs=1e-12)
            assert panel["active_vs_G2"]["se"] == pytest.approx(fixed["adjacent_se"], abs=1e-12)
            assert panel["active_vs_founder"]["gain"] == pytest.approx(fixed["gain"], abs=1e-12)
            if series == "open_access":
                rejected = discarded[series, cohort, "3"]
                assert panel["active_vs_G2"]["gain"] == 0
                assert panel["proposal_vs_G2"]["gain"] == pytest.approx(rejected["gain_if_accepted"], abs=1e-12)


def test_contributions_close_and_sensitivity_is_paired(result):
    for series in result["series"].values():
        for panel in series["phases"].values():
            gain = panel["proposal_vs_G2"]["gain"]
            assert sum(v["gain"] for v in panel["contributions"].values()) == pytest.approx(gain, abs=1e-15)
            if panel["year"] == 2025:
                locked = panel["audit_winners_refit"]["gain"]
                assert panel["reranked_minus_frozen"]["gain"] == pytest.approx(gain - locked, abs=1e-15)
                added = panel["proposal_gain_from_reranking"]["gain"] - panel["G2_gain_from_reranking"]["gain"]
                assert added == pytest.approx(gain - locked, abs=1e-15)
                titles = panel["by_question_mark"].values()
                assert sum(x["contribution_to_total_gain"] for x in titles) == pytest.approx(gain, abs=1e-15)


@pytest.mark.parametrize(("series", "action", "reversals"), [
    ("review_indexing", "rollback", 2), ("ssh_repeat", "accept", 0),
])
def test_review_signals_and_retrospective_decisions(result, series, action, reversals):
    record = result["series"][series]
    assert record["decision"] == "accept"
    audit = record["phases"]["audit"]
    assert audit["journal_deletion"]["sign_reversals"] == reversals
    flags = record["retrospective_rule"]
    assert flags["failure_probability"] == 0.25 and flags["audit_multiplier"] == 0.5
    assert flags["action"] == action
    assert flags["audit_flags"]["single_journal"] == (reversals > 0)
    assert flags["audit_flags"]["below_or_at_margin"] == (reversals > 0)
    held = record["phases"]["original"]
    assert held["by_question_mark"]["1"]["n"] == 2
    assert held["by_question_mark"]["1"]["contribution_to_partition_gain"] < 0
    assert held["by_question_mark"]["0"]["contribution_to_partition_gain"] > 0
    ext = record["phases"]["external"]
    assert ext["contributions"]["prior"] == ext["proposal_vs_G2"]
    for panel in record["phases"].values():
        assert panel["G2"]["changed_winner_deletions"] == 0
        assert panel["proposal"]["changed_winner_deletions"] == 0


def test_open_access_gate_winner_instability_does_not_override_rejection(result):
    record = result["series"]["open_access"]
    assert record["retrospective_rule"]["action"] == "reject"
    assert record["phases"]["gate"]["G2"]["changed_winner_deletions"] == 71
    assert record["phases"]["external"]["proposal_vs_G2"]["gain"] < 0


def test_saved_diagnostics_match_full_replay(result, tmp_path):
    archived = json.loads((d.OUTPUT / "diagnosis.json").read_text(encoding="utf8"))
    d.cc.compare(result, archived, "diagnosis")
    d.write(result, tmp_path)
    with (tmp_path / "diagnosis.csv").open(encoding="utf8") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 12
    assert {(r["series"], r["phase"]) for r in rows} == {
        (s, phase) for s in d.SERIES for phase in ("gate", "audit", "original", "external")}
