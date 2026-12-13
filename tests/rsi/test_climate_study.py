"""Chronology, tamper resistance and resumable local Scientist behavior."""

from __future__ import annotations

import json
from copy import deepcopy

import numpy as np
import pytest

from agent.scientist.climate import study
from agent.scientist.climate.__main__ import main
from agent.scientist.climate.policy import LEARNERS
from agent.scientist.climate.session import apply_file, learn_file, restore


@pytest.fixture
def series():
    return np.random.default_rng(24).uniform(0.1, 6, (130, 12))


@pytest.fixture
def archive(series, monkeypatch):
    state = {"history": "0101", "adapt": "0102", "evaluation": ["0103"], "region": "test"}
    split = {"states": {"01": state}}
    data = {
        (task, uid): series[:n].copy()
        for uid, n in (("0101", 110), ("0102", 120), ("0103", 120))
        for task in ("temp", "rain")
    }
    monkeypatch.setattr(study, "manifest", lambda _: split)

    def load(_, *, reveal=False):
        if reveal:
            pytest.fail("Held-out data requested")
        return data

    monkeypatch.setattr(study, "load", load)
    return split, data


def test_seal_and_replay(archive, tmp_path):
    ledger = tmp_path / "run"
    key = study.seal(None, ledger)
    plan, predictions = study.verify(None, ledger, key)
    assert len(predictions) == 2
    for row in predictions:
        arms = row["predictions"]
        assert set(arms) == set(study.ARMS)
        assert all(arms[a][0] == arms["frozen"][0] for a in LEARNERS)
        assert all(arms[a] == [arms[a][0]] * 5 for a in ("base", "normal", "frozen"))
    lines = [json.loads(x) for x in (ledger / "adaptation.jsonl").read_bytes().splitlines()]
    assert len(lines) == 2 * len(LEARNERS)
    assert all(len(x["steps"]) == 5 for x in lines)
    with pytest.raises(FileExistsError):
        study.seal(None, ledger)
    with pytest.raises(ValueError, match="digest"):
        study.verify(None, ledger, "0" * 64)
    with pytest.raises(ValueError, match="Incomplete"):
        study.score(None, ledger, key, tmp_path / "partial")
    assert plan == archive[0]


@pytest.mark.parametrize("file", study.FILES)
def test_tamper_and_forged_digest_fail_before_reveal(archive, tmp_path, file):
    ledger = tmp_path / "ledger"
    key = study.seal(None, ledger)
    (ledger / file).write_bytes(b'{"forged":true}\n')
    with pytest.raises(ValueError, match="digest"):
        study.score(None, ledger, key, tmp_path / "score")
    signature = ledger / "seal.json"
    signature.write_bytes(study.encode(study.signature(ledger)))
    with pytest.raises(ValueError, match="mismatch|replay"):
        study.score(None, ledger, study.sha(signature), tmp_path / "forged")


def test_boundaries_and_failed_tasks(archive, series):
    plan, data = archive
    data["temp", "0103"][119, 0] = np.nan
    preds, fail = study.generate(plan, data, lambda _: None, lambda _: None)
    assert len(fail) == 1 + len(study.ARMS) * 5
    with pytest.raises(ValueError):
        study.generate(plan, {**data, ("temp", "0103"): series}, lambda _: None, lambda _: None)
    with pytest.raises(ValueError):
        study.trajectory("01", "temp", "frozen", series)
    with pytest.raises(ValueError):
        study.reset({}, series)
    for t in ("temp", "rain"):
        data[t, "0103"] = np.vstack((data[t, "0103"], series[-10:]))
    rows, events = study.evaluate(plan, preds, data)
    assert len(events) == 2
    assert all(loss == [5.0] * 5 for loss in rows[1]["loss"].values())
    with pytest.raises(ValueError, match="evaluation"):
        study.evaluate(plan, preds + preds[:1], data)
    with pytest.raises(ValueError, match="evaluation"):
        study.evaluate(plan, preds[:1], data)
    broken = deepcopy(preds)
    broken[0]["predictions"]["adaptive"].pop()
    with pytest.raises(ValueError, match="checkpoint"):
        study.evaluate(plan, broken, data)
    data["rain", "0103"][-1, 3] = np.nan
    rows, events = study.evaluate(plan, preds, data)
    assert not events[0]["valid_target"]
    assert all(v == [5.0] * 5 for v in rows[0]["loss"].values())


def block(values, start, division="0101"):
    return {"division": division, "first_year": 1895 + start, "task": "temp", "values": values.tolist()}


def test_persistent_policy_replays_study_decisions(tmp_path, series, capsys):
    paths = []
    parent = key = None
    for i in range(4):
        source = tmp_path / f"episode-{i}.json"
        study.write(source, block(series[i * 20 : i * 20 + 50], i * 20))
        dst = tmp_path / f"policy-{i}.json"
        args = ["learn", str(source), str(dst)]
        if parent:
            args += ["--parent", str(parent), "--checksum", key]
        main(args)
        parent, key = dst, capsys.readouterr().out.strip()
        paths.append((dst, key))
    trail = study.trajectory("01", "temp", "adaptive", series[:110])
    assert restore(parent, key)["policy"] == trail["policies"][-1]
    assert all(study.sha(p) == s for p, s in paths)
    a, b, out = (tmp_path / n for n in ("adapt", "context", "out"))
    study.write(a, block(series[80:120], 80, "0102"))
    study.write(b, block(series[90:120], 90, "0103"))
    main(["forecast", str(parent), key, str(a), str(b), str(out)])
    result = json.loads(out.read_bytes())
    assert result["decision"] == study.reset(trail, series[:120])["steps"][4]
    assert result["first_forecast_year"] == 2015 and len(result["forecast"]) == 12
    with pytest.raises(FileExistsError):
        apply_file(parent, key, a, b, out)
    with pytest.raises(ValueError, match="distinct"):
        apply_file(parent, key, a, _same(tmp_path, series), out)
    with pytest.raises(ValueError, match="digest"):
        restore(parent, "invalid")
    changed = json.loads(parent.read_bytes())
    changed["episodes"][0]["trace"]["probes"] = []
    parent.write_bytes(study.encode(changed))
    with pytest.raises(ValueError, match="reproduced"):
        restore(parent, study.sha(parent))


def _same(folder, series):
    path = folder / "reused"
    study.write(path, block(series[90:120], 90, "0102"))
    return path


def test_history_overlap_and_cross_series_rejected(tmp_path, series):
    first, second, dst, other = [tmp_path / n for n in ("a", "b", "history", "next")]
    study.write(first, block(series[:50], 0))
    key = learn_file(first, dst)
    with pytest.raises(ValueError, match="both"):
        learn_file(first, other, dst)
    with pytest.raises(ValueError, match="decades"):
        learn_file(first, other, dst, key)
    study.write(second, block(series[20:70], 20, "0102"))
    with pytest.raises(ValueError, match="switch"):
        learn_file(second, other, dst, key)
    assert not other.exists()
