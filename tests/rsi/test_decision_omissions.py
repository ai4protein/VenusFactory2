from copy import deepcopy

from scripts.evidence_lab import decision_omissions as diag


def test_suppress_increment_preserves_denominator():
    credit = diag.credit
    valid = {"decision": "reject", "mistake": "false_reject",
             "gate": {"year": 2013, "previous": "field", "selected": "field"},
             "audit": {"year": 2014}, "feedback": {"year": 2015, "gain": 1, "se": 1}}
    old = deepcopy(valid)
    suppressed = diag.omit(valid, "false_reject")
    assert valid == old and diag.omit(valid, "false_accept") == old
    a = credit.update(credit.initial(), [valid, suppressed], before=2016)
    b = credit.update(credit.initial(), [valid], before=2016)
    assert a["gate"][0] == b["gate"][0]/2 > 0


def test_all_omissions_match_sealed_histories():
    table = diag.analyze(diag.exp.BASE)
    assert len(table) == 30
    for r in table:
        if r["generation"] == (1 if r["sample"] == "live" else 0):
            assert r["retention_changes"] == r["action_changes"] == 0
    assert diag.score.stats.as_csv(table) == (diag.exp.BASE / "omissions.csv").read_text(encoding="utf8")
