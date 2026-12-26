"""Only synthetic bibliographic records. Do not open real study outcomes."""
import gzip
from hashlib import sha256
import json

import pytest

from scripts.evidence_lab import attribution_overlap as study

corpus = study.corpus


def article(i, **kw):
    return {"pmid": str(i), "doi": None, "title": f"record {i}", **kw}


def question(key, year, *gold):
    return dict(question_id=key, question="Protein " + key.split("-")[0],
                max_year=year, bioasq_year=year, gold=gold)


def pool(key, *articles):
    assert len(articles) == corpus.POOL
    return dict(provider="elicit", question_id=key,
                candidates=[dict(a, rank=i, year=2017) for i, a in enumerate(articles, 1)][::-1])


def sample(path, monkeypatch, invalid=None):
    monkeypatch.setattr(corpus, "POOL", 4)
    monkeypatch.setattr(corpus, "BUDGET", 2)
    records = [
        question("early", 2018, article(1), article(2, doi="10.1/example")),
        question("mixed-a", 2018, article(5)),
        question("mixed-b", 2019, article(6)),
        question("late", 2019, article(3), article(4)),
        question("null", 2022, article(7)),
        question("marginal", 2023, article(8)),
        question("unaffected", 2025, article(9)),
    ]
    rows = [
        pool("late", article(10, title="RECORD-1"), article(3), article(11), article(4)),
        pool("null", article(1), article(3), article(13, doi="DOI:10.1/EXAMPLE"), article(14)),
        pool("marginal", article(1), article(3), article(8), article(14)),
        pool("mixed-a", article(4), article(8), article(9), article(11)),
        pool("mixed-b", article(4), article(8), article(9), article(11)),
        pool("early", article(1), article(3), article(14), article(15)),
        pool("unaffected", article(4), article(9), article(5), article(8)),
    ]
    if invalid == "missing":
        rows.pop()
    elif invalid == "duplicate":
        rows.append(rows[-1])
    elif invalid == "rank":
        rows[0]["candidates"][0]["rank"] = 1
    monkeypatch.setattr(corpus, "N", len(records))
    (path / corpus.QUESTIONS).write_text("\n".join(map(json.dumps, records)), encoding="utf8")
    with gzip.open(path / corpus.RANKINGS, "wt", encoding="utf8") as f:
        f.write("\n".join(map(json.dumps, rows)))
    files = {f.name: sha256(f.read_bytes()).hexdigest() for f in path.iterdir()}
    monkeypatch.setattr(corpus, "HASHES", files)


def test_early_only_purge_preserves_denominators_and_every_late_question(tmp_path, monkeypatch):
    sample(tmp_path, monkeypatch)
    result = study.build(tmp_path)
    metadata = result["meta"]
    assert (metadata["early_only"], metadata["late_only"], metadata["both_periods"]) == (1, 4, 1)
    assert metadata["omitted_questions"] == 2
    assert metadata["question_interaction"] == dict(neither=1, only_gold=0, only_pool=2, both=1)
    assert metadata["initial_candidates"] == 16
    assert metadata["removed"]["count"] == 9 and metadata["remaining_candidates"] == 7
    assert metadata["removed"]["source_interaction"] == dict(references=1, candidates=5, both=3)
    assert metadata["removed"]["matched_fields"] == {"title": 1, "doi": 1, "pmid+title": 7}
    assert metadata["flagged_gold"]["count"] == 1
    assert metadata["later_gold"] == 5 and metadata["available_reads"] == 5
    assert metadata["remaining_pool_sizes"] == {"0": 1, "1": 1, "2": 1, "4": 1}
    assert metadata["reduced_budget"] == 2 and metadata["empty_pools"] == 1
    assert not any(metadata["residual_overlap"].values())
    by_year = {r["year"]: r for r in result["rows"]}
    assert set(by_year) == {2019, 2022, 2023, 2025}
    assert by_year[2019]["gold"] == 2 and by_year[2019]["hits"] == [1] * 9
    assert by_year[2022]["hits"] == [0] * 9
    assert by_year[2023]["hits"] == [1] * 9
    assert by_year[2025]["hits"][0] == 1
    assert "record " not in json.dumps(result)
    assert result == study.build(tmp_path)
    original = corpus.build(tmp_path)
    earlier = {r["family"] for r in original["rows"] if r["year"] <= 2018}
    assert {r["topic"] for r in original["rows"] if r["family"] not in earlier} == {
        r["topic"] for r in result["rows"]}
    for row in result["rows"]:
        before = next(r for r in original["rows"] if r["topic"] == row["topic"])
        assert all(before[k] == row[k] for k in ("topic", "family", "year", "gold"))


@pytest.mark.parametrize("invalid", ["rank", "duplicate", "missing"])
def test_corrupted_pools(tmp_path, monkeypatch, invalid):
    sample(tmp_path, monkeypatch, invalid)
    with pytest.raises(ValueError):
        study.build(tmp_path)


def test_surviving_alias_audit_is_independent(tmp_path, monkeypatch):
    sample(tmp_path, monkeypatch)
    monkeypatch.setattr(study._Contacts, "flag", lambda self, keys: False)
    with pytest.raises(ValueError, match="purge"):
        study.build(tmp_path)
