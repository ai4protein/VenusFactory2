"""Feedback panel collection checks. No network calls or outcome analysis."""
import csv
import io
import json
import re
from collections import Counter

import pytest

from scripts.evidence_lab import collect_feedback as collector

INFO = {"year": 2017, "panel": "A", "field": "protein_binding"}


def article(i):
    return {
        "source": "MED", "pmid": str(i), "id": str(i), "pubYear": "2017", "journalTitle": "Example Journal",
        "pubType": "Journal Article", "isOpenAccess": "N", "doi": f"10.0000/test{i}",
        "title": f"Item {i}: metadata?", "hasReferences": "Y", "hasSuppl": "N",
    }


def test_selection_order_is_independent_of_flags_and_arrival():
    rows = [article(i) for i in range(1, 10)]
    inverse = [dict(r, hasReferences="N", hasSuppl="Y") for r in reversed(rows)]
    kept, exclusions = collector.select(rows, INFO, set(), set(), take=3)
    other, other_exclusions = collector.select(inverse, INFO, set(), set(), take=3)
    assert exclusions == other_exclusions == {"over_quota": 6}
    assert [r["id"] for r in kept] == [r["id"] for r in other]
    for row in kept:
        assert list(row) == collector.COLUMNS
        assert (row["references"], row["supplement"]) == (1, 0)
        assert (row["words"], row["question"], row["colon"]) == (3, 1, 1)
        assert re.fullmatch("[a-f0-9]{20}", row["journal"])
    assert all((r["references"], r["supplement"]) == (0, 1) for r in other)


def test_prior_duplicate_and_invalid_rows_removed_before_quota():
    prior = {("pmid", "1"), ("doi", "10.0000/test2")}
    invalid = [dict(article(3), hasSuppl=""), dict(article(4), hasReferences=None)]
    items = [*invalid, article(1), article(2), dict(article(5), source="PMC"),
             article(6), dict(article(7), title="ITEM 6, Metadata")]
    kept, removed = collector.select(items, INFO, prior, set())
    assert len(kept) == 1
    assert removed == {"prior_corpus": 2, "missing_or_invalid_flag": 2, "invalid_metadata": 1, "duplicate": 1}


def test_incomplete_lookup_aborts(monkeypatch):
    monkeypatch.setattr(collector, "request", lambda *args: ({}, [article(1)]))
    with pytest.raises(ValueError, match="Incomplete prior PMID batch 3"):
        collector.lookup((3, ["1", "2"]), [])


def test_failed_collection_leaves_audit_only(monkeypatch, tmp_path):
    def fail(url, log):
        log.append({"url": url, "attempt": 1, "error": "TimeoutError"})
        raise TimeoutError()

    monkeypatch.setattr(collector, "previous_samples", lambda path: (set(), [], ["1"]))
    monkeypatch.setattr(collector.base, "fetch", fail)
    monkeypatch.setattr(collector.time, "sleep", lambda _: None)
    with pytest.raises(TimeoutError):
        collector.collect(tmp_path, tmp_path)
    log, = tmp_path.iterdir()
    assert log.name.startswith("collection-failure-")
    assert json.loads(log.read_bytes())["request_failures"] == [
        {"label": "lookup/1", "attempt": 1, "error": "TimeoutError"}
    ]


def test_no_overwrite(tmp_path):
    path = tmp_path / "records.csv"
    path.write_bytes(b"unchanged")
    with pytest.raises(FileExistsError):
        collector.collect(tmp_path, tmp_path)
    assert path.read_bytes() == b"unchanged"


def test_replacement_terms_follow_coverage_check():
    folder = collector.DEST
    initial = json.loads((folder / "collection-coverage-initial.json").read_bytes())
    exhausted = {p["field"] for p in initial["probes"] if p["eligible_to_quota"] == 0}
    assert exhausted == {"protein_folding", "protein_structure", "protein_interactions", "protein_stability"}
    for item in initial["probes"]:
        assert item["received"] == item["eligible_to_quota"] + sum(item["exclusions"].values())
        if item["field"] in exhausted and item["received"] < item["hits"]:
            cursor = json.loads((folder / f"collection-coverage-{item['field']}.json").read_bytes())
            assert cursor["unique_IDS"] == item["hits"]
            assert cursor["eligible_to_quota"] == 0
            for page in cursor["pages"]:
                assert page["received"] == sum(page["exclusions"].values())
    replacement = json.loads((folder / "collection-coverage-alternatives.json").read_bytes())
    probes = initial["probes"] + replacement["probes"]
    sufficient = {p["field"] for p in probes if p["eligible_to_quota"] == 100}
    selected = {f for group in collector.PANELS.values() for f in group}
    assert len(selected) == 6 and selected <= sufficient and selected.isdisjoint(exhausted)


def test_frozen_panels_and_provenance():
    content = (collector.DEST / "records.csv").read_bytes().replace(b"\r\n", b"\n")
    manifest = json.loads((collector.DEST / "provenance.json").read_bytes())
    assert collector.base.digest(content) == manifest["sha256"]
    assert manifest["panels"] == collector.PANELS
    assert list(manifest["definitions"]) == collector.COLUMNS
    assert len(manifest["previous_samples"]) == 5
    assert sum(q["received"] for q in manifest["lookup"]["queries"]) == 3900
    reader = csv.DictReader(io.StringIO(content.decode()))
    assert reader.fieldnames == collector.COLUMNS
    rows = list(reader)
    ids = {r["id"] for r in rows}
    assert len(ids) == len(rows) == manifest["rows"] == 6600
    for folder in (collector.base.DATA, collector.external.DEST):
        with (folder / "records.csv").open(encoding="utf8", newline="") as f:
            assert ids.isdisjoint(r["id"] for r in csv.DictReader(f))
    assert Counter((r["panel"], r["field"], int(r["year"])) for r in rows) == {
        (p, f, y): 100 for p, fields in collector.PANELS.items() for f in fields for y in range(2015, 2026)
    }
    for r in rows:
        assert re.fullmatch("MED/[1-9][0-9]*", r["id"])
        assert re.fullmatch("[a-f0-9]{20}", r["journal"])
        assert int(r["words"]) > 0
        assert all(r[c] in ("0", "1") for c in ("question", "colon", "references", "supplement"))
    assert len(manifest["pages"]) == 66
    for page in manifest["pages"]:
        assert page["retained"] == 100
        assert page["received"] == page["retained"] + sum(page["exclusions"].values())
        phrase = page["field"].replace("_", " ")
        assert page["query"] == f'SRC:MED AND PUB_YEAR:{page["year"]} AND TITLE_ABS:"{phrase}"'
