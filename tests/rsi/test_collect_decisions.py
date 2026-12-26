"""Verify sampling and identity only on real data. Endpoint tests use synthetic records."""
import csv
import io
import json
from collections import Counter

import pytest

from scripts.evidence_lab import collect_decisions as study

INFO = {"panel": "A", "year": 2011, "field": "protein_content"}


def article(i, **changes):
    return {
        "source": "MED", "pmid": str(i), "id": str(i), "pubYear": "2011", "pubType": "Journal Article",
        "journalTitle": "Example", "title": f"Test paper {i}: example?", "doi": f"10.0000/synthetic{i}",
        "isOpenAccess": "N", "hasPDF": "N", "citedByCount": 4, **changes,
    }


def test_endpoint_logic_and_selection_order_on_synthetic_rows():
    rows = [article(i) for i in range(1, 10)]
    other = [dict(r, hasPDF="Y", citedByCount=5) for r in reversed(rows)]
    low, ex1 = study.select(rows, INFO, set(), set(), take=3)
    high, ex2 = study.select(other, INFO, set(), set(), take=3)
    assert [r["id"] for r in low] == [r["id"] for r in high]
    assert ex1 == ex2 == {"over_quota": 6}
    assert all(list(r) == study.COLUMNS for r in low + high)
    assert all(r["pdf"] == r["cited"] == 0 for r in low)
    assert all(r["pdf"] == r["cited"] == 1 for r in high)


def test_invalid_values_and_prior_duplicates_are_excluded():
    rows = [article(1), article(2), article(3), article(4, citedByCount="5"), article(5, citedByCount=-1),
            article(6, citedByCount=True), article(7, hasPDF=None), article(8, title="Test paper 3, EXAMPLE")]
    previous = {("pmid", "1"), ("doi", "10.0000/synthetic2")}
    kept, excluded = study.select(rows, INFO, previous, set())
    assert len(kept) == 1
    assert excluded == {"prior_corpus": 2, "duplicate": 1, "missing_or_invalid_endpoint": 4}


def test_prevent_overwrite_and_log_incomplete_quota(tmp_path, monkeypatch):
    monkeypatch.setattr(study, "page", lambda s, log: (INFO, []))
    with pytest.raises(ValueError, match="Incomplete"):
        study.collect(tmp_path, tmp_path, {"A": ["protein_content"]}, [2011], lambda _: (set(), [], []))
    failure, = tmp_path.iterdir()
    assert failure.name.startswith("collection-failure-")
    assert json.loads(failure.read_bytes())["pages"][0]["retained"] == 0
    path = tmp_path / "records.csv"
    path.write_bytes(b"previous")
    with pytest.raises(FileExistsError):
        study.collect(tmp_path, tmp_path)
    assert path.read_bytes() == b"previous"


def test_original_panel_metadata_and_independent_ids():
    folder = study.DEST
    source = json.loads((study.reserve.DEST / "provenance.json").read_bytes())
    meta = json.loads((folder / "provenance.json").read_bytes())
    assert source["sha256"] == study.RESERVE_SHA == meta["previous_samples"][-1]["sha256"]
    assert source["previous_samples"] == meta["previous_samples"][:-1]
    assert len(meta["previous_samples"]) == 7
    assert meta["panels"] == study.PANELS
    assert meta["years"] == list(range(2011, 2026))
    assert len(meta["pages"]) == 90
    assert sum(q["received"] for q in meta["lookup"]["queries"]) == 10800
    raw = (folder / "records.csv").read_bytes().replace(b"\r\n", b"\n")
    assert study.base.digest(raw) == meta["sha256"]
    reader = csv.DictReader(io.StringIO(raw.decode()))
    assert reader.fieldnames == list(meta["definitions"]) == study.COLUMNS
    design = [(r["id"], r["panel"], r["field"], int(r["year"])) for r in reader]
    ids = {r[0] for r in design}
    assert len(ids) == len(design) == meta["rows"] == 9000
    assert Counter(r[1:] for r in design) == {
        (p, f, y): 100 for p, fields in study.PANELS.items() for f in fields for y in range(2011, 2026)
    }
    for sample in meta["previous_samples"][3:]:
        with (study.base.ROOT / sample["path"]).open(encoding="utf8", newline="") as f:
            assert ids.isdisjoint(r["id"] for r in csv.DictReader(f))
    for page in meta["pages"]:
        assert page["retained"] == 100
        assert page["received"] == page["retained"] + sum(page["exclusions"].values())
        phrase = page["field"].replace("_", " ")
        assert page["query"] == f'SRC:MED AND PUB_YEAR:{page["year"]} AND TITLE_ABS:"{phrase}"'
