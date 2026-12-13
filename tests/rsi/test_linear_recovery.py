"""No downloads, survey labels, network or astronomical results are needed for unit checks."""

from __future__ import annotations

import gzip
import math

import numpy as np
import pytest
from scripts.rsi.linear import observations, study
from scripts.rsi.linear.investigator import BASE, FOUNDER, diagnostic, period, predict, train, update


def curve(f=4.0, skew=0.7):
    return {"frequency": [f, f + 1.0027], "dispersion": [[0.2, 0.195, 1.1], [0.5, 0.4, 0.7]], "skew": skew}


def test_measurements_recover_an_irregular_clock_without_a_catalogue():
    rng = np.random.default_rng(447)
    t = rng.uniform(0, 750, 360)
    mag = 15 + 0.32 * np.sin(2 * np.pi * t / 0.476) + rng.normal(scale=0.022, size=len(t))
    data = observations.measurements(np.column_stack((t, mag, np.full_like(t, 0.03))))
    assert diagnostic(period(data, BASE), 0.476) == "hit"
    assert set(data) == {"frequency", "dispersion", "skew", "observations"}


def test_inadequate_curves_stay_in_the_ledger():
    uid, data = observations.process((902, b"1 2 3\n2 3 4\n"))
    assert uid == 902 and "short_curve" in data["failure"]
    for edit in (BASE, *FOUNDER):
        assert period(data, edit) is None


@pytest.mark.parametrize(
    "value,code",
    [
        (1.0005, "hit"),
        (0.5, "twice"),
        (2.0, "half"),
        (1 / (1 + observations.SIDEREAL), "sidereal"),
        (None, "no_solution"),
        (math.nan, "no_solution"),
        (math.inf, "no_solution"),
        (-3.0, "no_solution"),
        (1.004, "other"),
    ],
)
def test_strict_recovery_counts_only_the_orbital_period(value, code):
    assert diagnostic(value, 1.0) == code


def test_split_excludes_near_neighbors_and_disjoint_coverage(monkeypatch):
    monkeypatch.setattr(observations, "COUNT", 1)
    monkeypatch.setattr(observations, "WIDTH", 3)
    sky = {1: (1, 0), 2: (2, 1), 3: (3, 0), 4: (3.001, 0), 5: (6, 1), 6: (8, 1)}
    curves = {1, 2, 3, 4, 5, 7}
    plan = observations.allocate(sky, curves)
    assert plan == observations.allocate(dict(reversed(list(sky.items()))), curves)
    assert plan["excluded"] == {"near_pair": [3, 4], "no_catalogue": [7], "no_curve": [6], "unallocated": []}
    assert set(observations.memberships(plan)) == {1, 2, 5}
    with pytest.raises(ValueError):
        observations.memberships({"lineages": [[1, 1, 2]]})


def test_candidate_replaces_a_slot_and_the_next_generation_inherits_it():
    stars = list(range(72))
    curves = {i: curve() for i in stars}
    refs = dict.fromkeys(stars, 0.5)
    h = train(stars, curves, refs)
    assert h["evolving"]["states"][0] == h["fixed"]["states"][0]
    a = h["evolving"]["steps"][0]
    assert a["error"] == "twice" and len(a["trials"]) == 3
    assert a["adopted"] > 0 and a["child"]["solver"] == "faint_tail"
    assert h["evolving"]["steps"][1]["parent"] == a["child"]
    assert h["fixed"]["steps"][0]["preferred"] == a["preferred"]
    assert all(f["adopted"] == 0 and f["child"]["menu"] == list(FOUNDER) for f in h["fixed"]["steps"])
    assert all(len(t["tests"]) == 4 for arm in h.values() for s in arm["steps"] for t in s["trials"])


def test_selection_losses_remain_and_parent_wins_ties():
    stars = list(range(72))
    h = train(stars, {i: curve() for i in stars}, {i: 0.5 if i % 24 < 12 else 0.25 for i in stars})
    first = h["evolving"]["steps"][0]
    assert first["adopted"] == 0
    assert first["trials"][1]["check"]["outcomes"] == ["half"] * 12
    assert first["trials"][0]["chosen"] == 0
    with pytest.raises(ValueError):
        update(BASE, ["short"] * 3, stars, {}, [])


def test_history_and_adaptation_reject_unassigned_labels():
    stars = list(range(128))
    curves = {i: curve() for i in stars}
    history = dict.fromkeys(stars[:72], 0.5)
    with pytest.raises(ValueError):
        train(stars[:72], curves, {**history, 90: 1.5})
    trace = train(stars[:72], curves, history)
    with pytest.raises(ValueError, match="Historical object reused"):
        predict(trace, stars[72:88], [0] + stars[89:], curves, {})
    known = {k: 0.5 if k % 2 else 0.25 for k in stars[72:88]}
    with pytest.raises(ValueError):
        predict(trace, stars[72:88], stars[88:], curves, {**known, 90: 1.5})
    with pytest.raises(ValueError):
        predict(trace, stars[72:88], stars[87:-1], curves, known)
    submission = predict(trace, stars[72:88], stars[88:], curves, known)
    for g in submission["generations"]:
        assert len(g["changes"]) == 16 and all(t["tests"][0]["solver"] == BASE for t in g["changes"])
        assert g["changes"][0]["tests"][0]["outcomes"] != g["changes"][1]["tests"][0]["outcomes"]
        assert g["arms"]["frozen"] == [BASE]
    assert submission["generations"][0]["changes"][0] == submission["generations"][0]["founder"]


def test_incomplete_and_harmonic_outcomes_remain_in_the_denominator():
    stars = list(range(40))
    truth = dict.fromkeys(stars, 0.5)
    arms = {key: [BASE] * size for key, size in study.WIDTHS.items()}
    forecasts = [{"generation": i, "days": {BASE: [0.5, 1.0, 0.25] + [None] * 37}, "arms": arms} for i in range(4)]
    packet = {"evaluation": stars, "generations": forecasts}
    strict, harm, log = study.score_lineage(packet, truth)
    assert all(values == [1 / 40] * 4 for values in strict.values())
    assert all(values == [3 / 40] * 4 for values in harm.values())
    assert log["generations"][0]["outcomes"][BASE].count("no_solution") == 37
    forecasts[1]["days"][BASE].pop()
    with pytest.raises(ValueError):
        study.score_lineage(packet, truth)


def test_catalogue_periods_outside_allowed_set_are_not_parsed(tmp_path, monkeypatch):
    path = tmp_path / "catalog.gz"
    with gzip.open(path, "wt") as f:
        f.write("# example\n0 0 0 0 0 0 -1 17\n0 0 0 0 0 0 HIDDEN 21\n")
    monkeypatch.setitem(study.PINS, observations.CATALOG, observations.sha(path))
    assert study.reference(path, {17}) == {17: 0.1}
    with pytest.raises(ValueError):
        study.reference(path, {17, 21})
    with pytest.raises(ValueError):
        study.reference(path, {17, 22})


def test_seal_replay_fails_before_reveal_when_a_trial_changes(tmp_path, monkeypatch):
    stars = list(range(128))
    curves = {i: curve() for i in stars}
    observations.write(tmp_path / "split.json", {})
    observations.write(tmp_path / "manifest.json", {})
    monkeypatch.setattr(study, "SPLIT", observations.sha(tmp_path / "split.json"))
    monkeypatch.setattr(study, "load_observations", lambda p: ([stars], curves))
    requested = []

    def references(path, allowed):
        requested.append(allowed)
        assert not allowed.intersection(stars[88:])
        return dict.fromkeys(allowed, 0.5)

    monkeypatch.setattr(study, "reference", references)
    dest = tmp_path / "ledger"
    key = study.seal(None, tmp_path, dest)
    assert requested == [set(stars[:72]), set(stars[72:88])]
    study.verified(None, tmp_path, dest, key)
    with pytest.raises(FileExistsError):
        study.seal(None, tmp_path, dest)
    bad = dest / "predictions.json"
    bad.write_bytes(bad.read_bytes() + b" ")
    with pytest.raises(ValueError, match="incomplete seal"):
        study.score(None, tmp_path, dest, key, tmp_path / "scored")
    assert not (tmp_path / "scored").exists()
