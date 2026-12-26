"""External-sample checks use no live services and never evaluate candidate performance."""
import csv
import io
import json
from collections import Counter

import pytest

from scripts.evidence_lab import collect as base
from scripts.evidence_lab import collect_external as heldout


def test_first_wave_rehydration_blocks_identifiers_dois_and_titles(monkeypatch):
    original = {"source": "MED", "id": "101", "pmid": "101", "doi": "10.0000/A", "title": "Sample: 1"}
    monkeypatch.setattr(heldout, "lite", lambda query, size: ({}, [original], []))
    keys, _, _ = heldout.lookup(["101"])
    assert keys == {("pmid", "101"), ("doi", "10.0000/a"), ("title_id", base.digest(b"sample1"))}
    with pytest.raises(ValueError, match="Incomplete"):
        heldout.lookup(["102"])
    with pytest.raises(ValueError, match="Incomplete"):
        heldout.lookup(["101", "102"])


def test_invalid_metadata_aborts_lookup(monkeypatch):
    row = {"source": "MED", "id": "101", "pmid": "101", "title": ""}
    monkeypatch.setattr(heldout, "lite", lambda query, size: ({}, [row], []))
    with pytest.raises(ValueError, match="Unusable"):
        heldout.lookup(["101"])


def test_prior_manifest_must_match(monkeypatch, tmp_path):
    monkeypatch.setattr(heldout, "first_wave", lambda: (["101"], {"previous_samples": ["prior"]}))
    monkeypatch.setattr(base, "exclusions", lambda _: (set(), ["other"]))
    with pytest.raises(ValueError, match="Reference corpora"):
        heldout.collect(tmp_path, tmp_path)
    assert not list(tmp_path.iterdir())


def test_no_overwrite(tmp_path):
    path = tmp_path / "records.csv"
    path.write_bytes(b"existing")
    with pytest.raises(FileExistsError):
        heldout.collect(tmp_path, tmp_path)
    assert path.read_bytes() == b"existing"


def test_holdout_identity_and_coverage():
    wave_ids, wave = heldout.first_wave()
    data = (heldout.DEST / "records.csv").read_bytes().replace(b"\r\n", b"\n")
    meta = json.loads((heldout.DEST / "provenance.json").read_text(encoding="utf8"))
    assert base.digest(data) == meta["sha256"]
    assert wave["sha256"] == meta["first_wave"]["sha256"]
    assert wave["previous_samples"] == meta["previous_samples"]
    assert sum(p["received"] for p in meta["first_wave"]["queries"]) == len(wave_ids)
    reader = csv.DictReader(io.StringIO(data.decode()))
    assert reader.fieldnames == base.COLUMNS
    records = list(reader)
    identifiers = {row["id"] for row in records}
    assert len(records) == len(identifiers) == meta["rows"] == 1200
    assert identifiers.isdisjoint({"MED/" + x for x in wave_ids})
    assert list(meta["fields"].values()) == ["mass spectrometry", "cell biology", "computational biology"]
    assert Counter((int(r["year"]), r["field"]) for r in records) == {
        (year, field): 100 for year in range(2022, 2026) for field in heldout.FIELDS
    }
    assert len(meta["pages"]) == 12
    for page in meta["pages"]:
        assert page["retained"] == 100
        assert page["received"] == page["retained"] + sum(page["exclusions"].values())
        assert page["query"] == f'SRC:MED AND PUB_YEAR:{page["year"]} AND TITLE_ABS:"{heldout.FIELDS[page["field"]]}"'
