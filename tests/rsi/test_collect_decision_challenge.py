"""Verify E/F sampling and prior snapshot identities independently of outcomes."""
import csv
import json
from collections import Counter

import pytest

from scripts.evidence_lab import collect_decision_challenge as challenge

transfer = challenge.transfer
study = transfer.study


def test_fixed_queries_have_not_been_used():
    prior = {"protein_engineering", "medical_imaging", "cardiac_rehabilitation", "protein_folding",
             "protein_structure", "protein_interactions", "protein_stability", "protein_dynamics"}
    for fields in (study.base.FIELDS, study.panel.external.FIELDS):
        prior.update(phrase.replace(" ", "_") for phrase in fields.values())
    for groups in (study.panel.PANELS, study.PANELS, transfer.PANELS):
        prior.update(field for names in groups.values() for field in names)
    assert challenge.PANELS == {
        "E": ["serum_protein", "dietary_protein", "protein_intake"],
        "F": ["protein_homeostasis", "protein_turnover", "protein_metabolism"],
    }
    assert prior.isdisjoint(f for fields in challenge.PANELS.values() for f in fields)


def test_corrupt_transfer_aborts_before_lookup(monkeypatch):
    source = json.loads((transfer.DEST / "provenance.json").read_bytes())
    monkeypatch.setattr(transfer, "references", lambda _: (set(), source["previous_samples"], []))
    monkeypatch.setattr(challenge, "TRANSFER_SHA", "bad")
    with pytest.raises(ValueError, match="Prior snapshot mismatch"):
        challenge.references(None)


def test_primary_and_transfer_are_unchanged():
    meta = json.loads((challenge.DEST / "provenance.json").read_bytes())
    assert len(meta["previous_samples"]) == 9
    for folder, sha, count in ((study.DEST, transfer.PRIMARY_SHA, 7), (transfer.DEST, challenge.TRANSFER_SHA, 8)):
        source = json.loads((folder / "provenance.json").read_bytes())
        raw = (folder / "records.csv").read_bytes().replace(b"\r\n", b"\n")
        assert study.base.digest(raw) == sha == source["sha256"]
        assert source["previous_samples"] == meta["previous_samples"][:count]
        assert meta["previous_samples"][count]["sha256"] == sha
        for key in ("definitions", "sampling", "page_size", "target_per_stratum", "result_type"):
            assert meta[key] == source[key]
    assert sum(q["received"] for q in meta["lookup"]["queries"]) == 22800


def test_query_coverage_and_article_identity():
    meta = json.loads((challenge.DEST / "provenance.json").read_bytes())
    path = challenge.DEST / "records.csv"
    assert study.base.digest(path.read_bytes().replace(b"\r\n", b"\n")) == meta["sha256"]
    with path.open(encoding="utf8", newline="") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == study.COLUMNS
        design = [(r["id"], int(r["year"]), r["panel"], r["field"]) for r in reader]
    ids = {r[0] for r in design}
    assert len(ids) == len(design) == meta["rows"] == 3000
    for sample in meta["previous_samples"][3:]:
        with (study.base.ROOT / sample["path"]).open(encoding="utf8", newline="") as f:
            assert ids.isdisjoint(r["id"] for r in csv.DictReader(f))
    expected = [(year, p, field) for year in range(2021, 2026)
                for p, fields in challenge.PANELS.items() for field in fields]
    assert Counter(r[1:] for r in design) == dict.fromkeys(expected, 100)
    for (year, p, field), page in zip(expected, meta["pages"], strict=True):
        assert (page["year"], page["panel"], page["field"]) == (year, p, field)
        assert page["retained"] == 100
        assert page["received"] == 100 + sum(page["exclusions"].values())
        assert page["query"] == f'SRC:MED AND PUB_YEAR:{year} AND TITLE_ABS:"{field.replace("_", " ")}"'
