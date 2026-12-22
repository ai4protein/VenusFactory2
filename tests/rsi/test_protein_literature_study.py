import json
from hashlib import sha256

import numpy as np
import pytest

from agent.scientist.protein_literature import controller, scoring, study
from agent.scientist.protein_literature.inference import ARMS, DOMAINS
from agent.scientist.review_study.collect import extract
from agent.scientist.review_study.policy import train as prior_train


def _entry(i, d, year, j):
    return {
        "year": year,
        "domain": d,
        "pmid": str(i),
        "journal": str(j),
        "title_id": str(i),
        "doi": "",
        "review": int((j + year) % 3 == 0),
        "x": extract("A review" if j % 2 else "5 new studies"),
    }


@pytest.fixture
def small(tmp_path, monkeypatch):
    a, b = [], []
    for d in ("imaging", "rehab", "protein"):
        for y in range(2008, 2025):
            for j in range(8):
                a.append(_entry(len(a), d, y, j))
    for d in DOMAINS:
        for j in range(13):
            b.append(_entry(1000 + len(b), d, 2025, j))
    protocol = tmp_path / "plan"
    monkeypatch.setattr(study, "PROTOCOL", protocol)

    def write():
        pinned = []
        for name, data in (("prior.jsonl", a), ("records.jsonl", b)):
            raw = b"".join(study.encode(r) for r in data)
            (tmp_path / name).write_bytes(raw)
            pinned.append(f"| {name} | {sha256(raw).hexdigest()} |")
        protocol.write_text("\n".join(pinned))

    write()
    monkeypatch.setattr(study, "SEEDS", [24])
    monkeypatch.setattr(scoring, "SEEDS", [24])
    monkeypatch.setattr(
        study,
        "experience",
        lambda folder: [
            {"seed": i, "gain": i / 9000.0, "gate": [float(i)] * 21, "audit": [float(i)] * 23} for i in range(24)
        ],
    )
    return a, b, write


def test_overlap_and_time_mask(small, tmp_path):
    a, b, write = small
    old, fresh = study.records(tmp_path)
    assert all(r["review"] is None for rr in fresh.values() for r in rr)
    with pytest.raises(ValueError, match="Unmasked"):
        study.designs(old["protein"], study.records(tmp_path, reveal=True)[1])
    b[0]["pmid"] = a[0]["pmid"]
    write()
    with pytest.raises(ValueError, match="Duplicate"):
        study.records(tmp_path)
    b[0]["year"] = 2024
    write()
    with pytest.raises(ValueError, match="cohort"):
        study.records(tmp_path)
    (tmp_path / "prior.jsonl").write_bytes(b"")
    with pytest.raises(ValueError, match="mismatch"):
        study.records(tmp_path)


def test_exact_replay_and_shared_paths(tmp_path, small, monkeypatch):
    ledger = tmp_path / "ledger"
    key = study.seal(tmp_path, ledger)
    output = tmp_path / "scores"
    with pytest.raises(FileExistsError):
        study.seal(tmp_path, ledger)
    monkeypatch.setattr(scoring, "summarize", lambda rows: {"n": len(rows)})
    scoring.score(tmp_path, ledger, key, output)
    assert json.loads((output / "summary.json").read_bytes()) == {"n": 39}
    assert len(json.loads((output / "decisions.json").read_bytes())) == 72
    with pytest.raises(FileExistsError):
        scoring.score(tmp_path, ledger, key, output)
    _, b, write = small
    for row in b:
        row["review"] = 1 - row["review"]
    write()
    study.seal(tmp_path, tmp_path / "flipped")
    for name in study.STREAMS:
        assert (ledger / (name + ".jsonl")).read_bytes() == (tmp_path / "flipped" / (name + ".jsonl")).read_bytes()
    (ledger / "history.jsonl").write_text("")
    with pytest.raises(ValueError, match="Invalid seal"):
        scoring.score(tmp_path, ledger, key, tmp_path / "again")


def test_controls_and_rollback(tmp_path, small, monkeypatch):
    old, _ = study.records(tmp_path)
    donors = {d: study.prepare(d, old[d])[0] for d in ("imaging", "rehab")}
    calibration = study.prepare("protein", old["protein"])[0]["calibration"]
    models = controller.fit(study.experience(tmp_path))
    for arm in ("legacy", "frozen", "always", "static"):
        prior, checks = prior_train("adaptive" if arm == "legacy" else arm, donors, "protein-literature-v5/24")
        steps, apps = study.train(arm, donors, calibration, models, 24)
        assert [r["deployed"] for r in steps] == prior[1:]
        assert [r["final"] for r in steps] == [r["final"] for r in checks]
        assert len(apps) == 5
    orig = study.policy.search

    def distinguish(policy, cal, key):
        r = orig(policy, cal, key)
        if key.endswith("/apply"):
            r["program"] = policy["center"]
        return r

    monkeypatch.setattr(study.policy, "search", distinguish)
    monkeypatch.setattr(controller, "predict", lambda m, x: {"mean": 1.0 if len(x) == 21 else -1.0, "se": 0.0})
    steps, apps = study.train("transfer", donors, calibration, models, 24)
    assert [r["final"]["action"] for r in steps] == ["rollback"] * 4
    assert all(r["deployed"] == r["parent"] == steps[0]["parent"] for r in steps)
    active, _ = study.predict_arm(np.ones((2, 6)), steps, apps)
    assert len(active) == 5 and all(v == active[0] for v in active)
    assert len(ARMS) == 7
