"""Collection tests use synthetic metadata or the frozen numeric sample, never live API calls."""
import csv
import json
import re
from collections import Counter
from urllib.error import HTTPError

import pytest

from scripts.evidence_lab import collect as corpus


def publication(i, **overrides):
    return {
        "id": str(i),
        "pmid": str(i),
        "source": "MED",
        "pubYear": "2020",
        "journalTitle": "Methods Journal",
        "pubType": "Journal Article; Review",
        "title": f"Review {i}: useful?",
        "isOpenAccess": "N",
        "doi": f"10.0000/{i}",
        **overrides,
    }


def test_numeric_record_preserves_labels_without_raw_fields():
    _, row = corpus.parse(publication(1), "bioinformatics", 2020)
    assert list(row) == corpus.COLUMNS
    assert row["id"] == "MED/1"
    assert re.fullmatch("[a-f0-9]{20}", row["journal"])
    assert (row["words"], row["question"], row["colon"]) == (3, 1, 1)
    assert (row["review"], row["open_access"]) == (1, 0)
    _, row = corpus.parse(publication(2, pubType="book review", isOpenAccess="Y"), "bioinformatics", 2020)
    assert (row["review"], row["open_access"]) == (0, 1)


@pytest.mark.parametrize("change", [
    {"source": "PMC"}, {"pubYear": "2021"}, {"pmid": "0"}, {"id": "anything"},
    {"title": "  "}, {"journalTitle": ""}, {"isOpenAccess": "?"}, {"pubType": None},
])
def test_reject_incomplete_metadata(change):
    assert corpus.parse(publication(1, **change), "proteomics", 2020) is None


def test_duplicates_excluded_across_samples_and_fields():
    previous, _ = corpus.parse(publication(1), "protein_structure", 2020)
    seen, _ = corpus.parse(publication(2), "proteomics", 2020)
    candidates = [
        publication(1, title="Another title", doi=""),
        publication(3, doi=" 10.0000/1 "),
        publication(4, title="review 1 USEFUL."),
        publication(2), publication(5, doi="10.0000/2"), publication(6, title="Review 2 Useful"),
        publication(7, doi=""), publication(8, doi=""), publication(9, pubYear="2001"),
    ]
    rows, rejected = corpus.select(candidates, "bioinformatics", 2020, previous, seen, take=2)
    assert {row["id"] for row in rows} == {"MED/7", "MED/8"}
    assert rejected == {"prior_corpus": 3, "duplicate": 3, "invalid_or_missing": 1}


def test_output_independent_of_response_order_and_outcomes():
    items = [publication(i) for i in range(1, 12)]
    changed = [dict(row, pubType="editorial", isOpenAccess="Y") for row in reversed(items)]

    def choose(records):
        result, _ = corpus.select(records, "bioinformatics", 2020, set(), set(), take=4)
        return [row["id"] for row in result]

    assert choose(items) == choose(changed)
    with pytest.raises(ValueError, match="Insufficient"):
        choose(items[:3])


@pytest.mark.parametrize(("code", "attempts"), [(400, 1), (429, 3), (502, 3)])
def test_permanent_error_and_bounded_retries(monkeypatch, code, attempts):
    monkeypatch.setattr(corpus.time, "sleep", lambda _: None)

    def failed(*args, **kwargs):
        raise HTTPError(corpus.API, code, "failure", None, None)

    monkeypatch.setattr(corpus, "urlopen", failed)
    log = []
    with pytest.raises(HTTPError):
        corpus.fetch(corpus.API, log)
    assert len(log) == attempts
    assert all(item["http"] == code for item in log)


def test_refuses_to_replace_frozen_directory(tmp_path):
    original = tmp_path / "records.csv"
    original.write_text("untouched")
    with pytest.raises(FileExistsError):
        corpus.collect(tmp_path, tmp_path)
    assert original.read_text() == "untouched"


def test_frozen_snapshot():
    data = corpus.DATA / "records.csv"
    meta = json.loads((corpus.DATA / "provenance.json").read_text(encoding="utf-8"))
    assert corpus.digest(data.read_bytes()) == meta["sha256"]
    with data.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        assert reader.fieldnames == corpus.COLUMNS
    assert meta["rows"] == len(rows) == len({row["id"] for row in rows})
    assert Counter((row["field"], int(row["year"])) for row in rows) == {
        (field, year): corpus.TAKE for year in corpus.YEARS for field in corpus.FIELDS
    }
    assert {p["path"] for p in meta["previous_samples"]} == set(corpus.PRIOR)
    for page in meta["pages"]:
        assert page["received"] == page["retained"] + sum(page["exclusions"].values())
    for row in rows:
        assert re.fullmatch(r"MED/[0-9]+", row["id"])
        assert re.fullmatch(r"[a-f0-9]{20}", row["journal"])
        assert 0 < int(row["words"])
        assert all(row[k] in ("0", "1") for k in ("question", "colon", "review", "open_access"))
