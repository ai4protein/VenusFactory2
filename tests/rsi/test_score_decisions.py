import csv
import io
import json

import pytest

from scripts.evidence_lab import score_decisions as report

exp = report.exp


def sample(base, transfer=False):
    folder = exp.directory(base, transfer)
    folder.mkdir(exist_ok=True)
    groups = {p: [p + str(n) for n in range(3)] for p in ("CD" if transfer else "AB")}
    first = 2021 if transfer else 2011
    out = ["id,year,field,journal,words,question,colon,panel,pdf,cited"]
    for year in range(first, 2026):
        for p, fields in groups.items():
            for f in fields:
                for n in range(100):
                    flag = int(n % 7 < (3 if year % 2 else 4))
                    out.append(f"{p}-{len(out)},{year},{f},j{n%17},{3+n%18},{n%2},{int(n%3==0)},{p},{flag},{n%2}")
    raw = ("\n".join(out) + "\n").encode()
    (folder / "records.csv").write_bytes(raw)
    meta = dict(sha256=exp.sha(raw), rows=len(out)-1, panels=groups)
    (folder / "provenance.json").write_text(json.dumps(meta))


def stub(row, question, fields, evidence):
    assert evidence
    name = row["id"]
    if name == "A-pdf-1-1-shared":
        row["error"] = "timeout"
        return None
    row.update(input_tokens=10, output_tokens=4, total_tokens=14)
    if name == "C-cited-2-1-probe":
        return "invalid JSON"
    g = json.loads(question.split("Evidence:\n")[-1])["generation"]
    if name == "B-cited-2-4-frozen":
        g = 1
    spec = dict(exp.engine.FOUNDER, prior=25+g)
    return json.dumps(dict(hypothesis="New grouping.", rationale="Less noise.",
                           falsifier="Higher loss.", program=json.dumps(spec)))


def test_missing_lock_blocks_scoring(tmp_path):
    with pytest.raises(ValueError, match="sealed"):
        report.tables(tmp_path)


def test_accounting_does_not_invent_missing_costs():
    items = [dict(status="probe", total_tokens=None, cost_usd=None, input_tokens=None, output_tokens=None,
                  cached_input_tokens=None, reconnections=None, reasoning_output_tokens=None, group=group)
             for group, count in [("shared", 12), ("learning", 36), ("frozen", 36), ("probe", 12)]
             for i in range(count)]
    audit = report.accounting(items)["all"]
    assert audit["missing_usage"] == 96 and audit["total_tokens"] is None and audit["unknown_price"] == 96
    with pytest.raises(ValueError, match="budget"):
        report.accounting(items[:-1])


def test_paired_reduction_has_correct_sign_for_help_and_harm():
    sample = [exp.engine.Article(str(i), 2025, "f", "j"+str(i%3), 1, 0, 0, 1) for i in range(300)]
    items = [dict(slot="one", decision="rollback", frozen="accept"),
             dict(slot="two", decision="accept", frozen="reject")]
    result = report.paired(items, {"one": (sample, [-.06]*300), "two": (sample, [.02]*300)}, "frozen")
    assert result["articles"] == 300
    assert result["reduction"] == pytest.approx(.04)
    assert result["se"] < 1e-14


def test_complete_study_with_expired_invalid_and_duplicated_slots(tmp_path):
    (tmp_path / "PROTOCOL.md").write_text("Synthetic")
    for transfer in (False, True):
        sample(tmp_path, transfer)
        exp.run(tmp_path, transfer=transfer, workers=3, complete=stub)
    outputs = report.tables(tmp_path)
    usage = json.loads(outputs["accounting.json"])
    assert usage["all"]["missing_usage"] == 1
    assert usage["all"]["total_tokens"] == 95*14
    assert usage["all"]["failed"] == 3
    decisions = list(csv.DictReader(io.StringIO(outputs["decisions.csv"])))
    assert len(decisions) == len({r["slot"] for r in decisions}) == 84
    assert {r["reason"] for r in decisions if r["decision"] == "failed"} == {"timeout", "repeated_policy"}
    probes = list(csv.DictReader(io.StringIO(outputs["transfer/contrasts.csv"])))
    assert all(int(r["proposals"]) == 12 and int(r["valid"]) == 33 for r in probes if r["section"] == "all")
    assert all(float(r["reduction"]) == 0 for r in probes if r["generation"] == "0")
    path = tmp_path / "calls/A-pdf-1-1-shared.json"
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="lock mismatch"):
        exp.run(tmp_path)


def test_frozen_study_replays_both_locks_and_all_outcomes():
    for name, content in report.tables().items():
        assert content == (exp.BASE / name).read_text(encoding="utf8")
