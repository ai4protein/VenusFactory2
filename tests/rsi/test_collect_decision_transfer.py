"""Audit transfer sample integrity without reading endpoint values for analysis."""
import csv
import io
import json
from collections import Counter

import pytest

from scripts.evidence_lab import collect_decision_transfer as transfer


def test_transfer_fields_are_new():
    study = transfer.study
    historical = {"protein_engineering", "medical_imaging", "cardiac_rehabilitation", "protein_folding",
                  "protein_structure", "protein_interactions", "protein_stability", "protein_dynamics"}
    historical.update(study.base.FIELDS)
    historical.update(study.panel.external.FIELDS)
    for groups in (study.panel.PANELS, study.PANELS):
        historical.update(f for fields in groups.values() for f in fields)
    fields = {f for fields in transfer.PANELS.values() for f in fields}
    assert len(fields) == 6 and fields.isdisjoint(historical)
    assert set(transfer.PANELS) == {"C", "D"}


def test_changed_primary_digest_aborts(monkeypatch):
    study = transfer.study
    monkeypatch.setattr(study, "references", lambda _: (set(), [], []))
    monkeypatch.setattr(transfer, "PRIMARY_SHA", "wrong")
    with pytest.raises(ValueError, match="Prior snapshot mismatch"):
        transfer.references(None)


def test_unchanged_primary_and_disjoint_transfer():
    study = transfer.study
    source = json.loads((study.DEST / "provenance.json").read_bytes())
    primary = (study.DEST / "records.csv").read_bytes().replace(b"\r\n", b"\n")
    assert study.base.digest(primary) == transfer.PRIMARY_SHA == source["sha256"]
    meta = json.loads((transfer.DEST / "provenance.json").read_bytes())
    data = (transfer.DEST / "records.csv").read_bytes().replace(b"\r\n", b"\n")
    assert study.base.digest(data) == meta["sha256"]
    assert meta["previous_samples"][:-1] == source["previous_samples"]
    assert meta["previous_samples"][-1]["sha256"] == transfer.PRIMARY_SHA
    assert len(meta["previous_samples"]) == 8
    for key in ("definitions", "sampling", "page_size", "target_per_stratum", "result_type"):
        assert meta[key] == source[key]
    assert meta["panels"] == transfer.PANELS and meta["years"] == list(range(2021, 2026))
    assert sum(q["received"] for q in meta["lookup"]["queries"]) == 19800
    reader = csv.DictReader(io.StringIO(data.decode()))
    assert reader.fieldnames == study.COLUMNS
    design = [(r["id"], r["panel"], r["field"], int(r["year"])) for r in reader]
    ids = {r[0] for r in design}
    assert len(ids) == len(design) == meta["rows"] == 3000
    assert Counter(r[1:] for r in design) == {
        (p, f, y): 100 for p, fields in transfer.PANELS.items() for f in fields for y in range(2021, 2026)
    }
    for sample in meta["previous_samples"][3:]:
        with (study.base.ROOT / sample["path"]).open(encoding="utf8", newline="") as f:
            assert ids.isdisjoint(r["id"] for r in csv.DictReader(f))
    assert len(meta["pages"]) == 30
    for page in meta["pages"]:
        assert page["retained"] == 100
        assert page["received"] == 100 + sum(page["exclusions"].values())
        phrase = page["field"].replace("_", " ")
        assert page["query"] == f'SRC:MED AND PUB_YEAR:{page["year"]} AND TITLE_ABS:"{phrase}"'
