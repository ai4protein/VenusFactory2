import json

import numpy as np
import pytest

from agent.scientist.review_study import __main__ as cli
from agent.scientist.review_study import data, scoring
from agent.scientist.review_study.collect import extract
from agent.scientist.review_study.inference import DOMAINS


@pytest.fixture
def inputs(tmp_path, monkeypatch):
    path = tmp_path / "records.jsonl"
    with path.open("w") as f:
        for i, d in enumerate(DOMAINS):
            for year in range(2008, 2025):
                for j in range(8):
                    uid = str(100000 * i + year * 10 + j)
                    r = {
                        "domain": d,
                        "year": year,
                        "pmid": uid,
                        "title_id": uid,
                        "doi": "",
                        "journal": str(j if j < 4 or year <= 2019 else j + 10),
                        "x": extract("Current advances" if j % 3 else "A study 1?"),
                        "review": int((year + j) % 3 == 1),
                    }
                    f.write(cli.encode(r))
    plan = tmp_path / "plan"
    plan.write_text(f"Records SHA-256 `{data.digest(path)}`")
    monkeypatch.setattr(data, "PROTOCOL", plan)
    monkeypatch.setattr(cli, "PROTOCOL", plan)
    monkeypatch.setattr(cli, "SEEDS", [0])
    return tmp_path


def test_chronology_and_mask(inputs):
    d = DOMAINS[0]
    raw = data.snapshot(inputs)[d]
    assert all(r["review"] is None for r in raw if r["year"] >= 2020)
    with pytest.raises(ValueError, match="Unmasked"):
        data.prepare(d, data.snapshot(inputs, reveal=True)[d])
    _, test, roster = data.prepare(d, raw)
    assert test.shape == (40, 6)
    assert sorted(sum(roster.values(), [])) == sorted(r["pmid"] for r in raw)
    journals = {r["pmid"]: r["journal"] for r in raw}
    for year in range(2013, 2020, 2):
        left, right = [{journals[p] for p in roster[f"{year}-{arm}"]} for arm in ("gate", "audit")]
        assert left.isdisjoint(right) and len(left) == len(right) == 4


def test_integrity_and_replay(inputs, monkeypatch):
    ledger, out = inputs / "sealed", inputs / "out"
    key = cli.seal(inputs, ledger)
    with pytest.raises(FileExistsError):
        cli.seal(inputs, ledger)
    cli.verify(ledger, key)
    with pytest.raises(ValueError, match="differs"):
        cli.verify(ledger, "0" * 64)
    rows = []

    def check(records, replay, output):
        assert replay != ledger and output == out
        for line in (replay / "predictions.jsonl").read_text().splitlines():
            item = json.loads(line)
            panel = scoring._panel(records[item["domain"]])
            assert item["pmids"] == panel["pmids"]
            for p in item["predictions"].values():
                rows.append(scoring._cost(panel, p, 5))
        output.mkdir()

    monkeypatch.setattr(cli, "evaluate", check)
    cli.score(inputs, ledger, key, out)
    assert len(rows) == 18 and np.isfinite(rows).all()
    assert json.loads((out / "verified.json").read_text())["seal"] == key
    with pytest.raises(FileExistsError):
        cli.score(inputs, ledger, key, out)
    monkeypatch.setattr(cli, "SEEDS", [])
    with pytest.raises(ValueError, match="replay mismatch"):
        cli.score(inputs, ledger, key, inputs / "repeat")
    (ledger / "history.jsonl").write_text("")
    with pytest.raises(ValueError, match="differs"):
        cli.verify(ledger, key)
    (inputs / "records.jsonl").write_text("")
    with pytest.raises(ValueError, match="digest"):
        data.snapshot(inputs)


def test_clustering_ranking_and_invalid():
    rec = [
        {"journal": j, "year": 2020, "pmid": str(i), "review": y}
        for i, (j, y) in enumerate([("a", 1), ("b", 0), ("b", 1)])
    ]
    p = scoring._panel(rec)
    q = [[0.5, 0.5, 0.0]]
    assert scoring._cost(p, q, 1).tolist() == [[0.25, 0.625]]
    assert next(scoring._recalls(p, {"base": q}))["found"] == 1
    for value in (float("nan"), float("inf"), 1.1, -0.1):
        with pytest.raises(ValueError):
            scoring._cost(p, [[value] * 3], 1)
