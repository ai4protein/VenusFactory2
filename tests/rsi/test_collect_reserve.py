"""Check sampling integrity without inspecting any outcome values or contacting the index."""
import csv
import io
import json
from collections import Counter

import pytest

from scripts.evidence_lab import collect_reserve as reserve


def test_frozen_reserve_has_requested_design_and_no_prior_csv_ids():
    folder = reserve.DEST
    panel = reserve.panel
    manifest = json.loads((folder / "provenance.json").read_bytes())
    source = json.loads((panel.DEST / "provenance.json").read_bytes())
    content = (folder / "records.csv").read_bytes().replace(b"\r\n", b"\n")
    assert panel.base.digest(content) == manifest["sha256"]
    assert manifest["definitions"] == source["definitions"]
    assert manifest["panels"] == source["panels"]
    assert manifest["years"] == [2025] and manifest["target_per_stratum"] == 50
    assert manifest["previous_samples"][:-1] == source["previous_samples"]
    assert manifest["previous_samples"][-1]["sha256"] == reserve.SNAPSHOT == source["sha256"]
    assert len(manifest["previous_samples"]) == 6
    lookups = manifest["lookup"]["queries"]
    assert [q["batch"] for q in lookups] == list(range(1, 89))
    assert sum(q["received"] for q in lookups) == 10500
    reader = csv.DictReader(io.StringIO(content.decode()))
    assert reader.fieldnames == panel.COLUMNS
    design = [(r["id"], r["panel"], r["field"], r["year"]) for r in reader]
    identifiers = {r[0] for r in design}
    assert len(identifiers) == len(design) == manifest["rows"] == 300
    assert Counter(r[1:] for r in design) == {
        (p, f, "2025"): 50 for p, fields in source["panels"].items() for f in fields
    }
    for previous in (panel.base.DATA, panel.external.DEST, panel.DEST):
        with (previous / "records.csv").open(encoding="utf8", newline="") as f:
            assert identifiers.isdisjoint(r["id"] for r in csv.DictReader(f))
    assert [p["query"] for p in manifest["pages"]] == [
        p["query"] for p in source["pages"] if p["year"] == 2025
    ]
    for page in manifest["pages"]:
        assert page["retained"] == 50
        assert page["received"] == page["retained"] + sum(page["exclusions"].values())


def test_existing_snapshot_is_protected(tmp_path):
    path = tmp_path / "records.csv"
    path.write_bytes(b"existing")
    with pytest.raises(FileExistsError):
        reserve.collect(tmp_path, tmp_path)
    assert path.read_bytes() == b"existing"


def test_incomplete_quota_preserves_failures_without_substitution(tmp_path, monkeypatch):
    panel = reserve.panel
    source = {"source": "test", "url": "test", "definitions": {}}
    monkeypatch.setattr(reserve, "references", lambda _: (set(), [], ["1"], source))

    def lookup(batch, log):
        log.append({"label": "lookup/1", "error": "TimeoutError"})
        return set(), {"batch": 1, "received": 1}

    def page(stratum, log):
        year, group, field = stratum
        return {"year": year, "panel": group, "field": field}, []

    monkeypatch.setattr(panel, "lookup", lookup)
    monkeypatch.setattr(panel, "page", page)
    with pytest.raises(ValueError, match="Incomplete"):
        reserve.collect(tmp_path, tmp_path)
    failure, = tmp_path.iterdir()
    assert failure.name.startswith("collection-failure-")
    manifest = json.loads(failure.read_bytes())
    assert manifest["request_failures"] == [{"label": "lookup/1", "error": "TimeoutError"}]
    assert [p["field"] for p in manifest["pages"]] == [f for fields in panel.PANELS.values() for f in fields]
    assert all(p["retained"] == 0 for p in manifest["pages"])


def test_changed_snapshot_aborts_before_lookup(monkeypatch, tmp_path):
    panel = reserve.panel
    metadata = {"sha256": "changed"}
    (tmp_path / "provenance.json").write_text(json.dumps(metadata), encoding="utf8")
    (tmp_path / "records.csv").write_bytes(b"changed")
    monkeypatch.setattr(panel, "DEST", tmp_path)
    monkeypatch.setattr(panel, "previous_samples", lambda _: (set(), [], []))
    with pytest.raises(ValueError, match="identity mismatch"):
        reserve.references(tmp_path)
