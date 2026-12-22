"""Synthetic gate and audit pairs for the bibliographic review study."""

import json
import math
from copy import deepcopy

import pytest

from agent.scientist.review_study.govern import close, propose


def score(gain, se=0.0):
    return {"gain": gain, "se": se}


def run(arm, gate, audit, memory=None):
    memory = [] if memory is None else memory
    verdict = propose(arm, memory, gate)
    return close(arm, memory, gate, json.loads(json.dumps(verdict)), audit)


@pytest.mark.parametrize(
    ("arm", "action"),
    [("adaptive", "rollback"), ("veto", "accept"), ("always", "accept"), ("static", "rollback"), ("frozen", "reject")],
)
def test_initial_adverse_audit_and_detached_history(arm, action):
    gate, audit = score(0.2), score(-0.3)
    memory = []
    result, history = run(arm, gate, audit, memory)
    assert result["action"] == action and result["reason"]
    assert result["gate_accept"] is (arm != "frozen")
    assert history == [{"gate": gate, "audit": audit}]
    assert json.loads(json.dumps([result, history], allow_nan=False)) == [result, history]
    gate["gain"] = audit["gain"] = 1.0
    assert not memory and history == [{"gate": score(0.2), "audit": score(-0.3)}]
    _, new = run(arm, gate, audit, history)
    assert len(new) == 2 and len(history) == 1
    new[0]["gate"]["gain"] = 2.0
    assert history[0]["gate"]["gain"] == 0.2


def test_rejected_proposal_changes_both_learned_arms():
    gate = score(0.2, 0.05)
    rejected, memory = run("adaptive", score(0.0), score(-0.2))
    assert rejected["action"] == "reject"
    assert propose("adaptive", [], gate)["accept"]
    verdict = propose("adaptive", memory, gate)
    assert verdict == propose("veto", memory, gate)
    assert verdict["optimism"] == pytest.approx(0.1)
    assert verdict["forecast"] == pytest.approx(0.1)
    assert verdict["threshold"] == verdict["uncertainty"] == pytest.approx(math.sqrt(0.05**2 + 1.5 * 0.1**2))
    assert not verdict["accept"]
    assert run("adaptive", gate, score(0.3), memory)[0]["action"] == "reject"
    assert run("static", gate, score(0.3), memory)[0]["action"] == "accept"


def test_learned_reliability_changes_rollback_with_equal_mean_error():
    memory = [{"gate": score(0.0), "audit": score(x)} for x in (0.1, -0.1)]
    gate, audit = score(0.2), score(-0.15)
    initial = run("adaptive", gate, audit)[0]
    learned = run("adaptive", gate, audit, memory)[0]
    noisy = run("adaptive", gate, score(-0.15, 0.3), memory)[0]
    assert initial["optimism"] == learned["optimism"] == 0.0
    assert initial["audit_weight"] == 0.5 and initial["action"] == "accept"
    assert learned["audit_weight"] == pytest.approx(2 / 3) and learned["action"] == "rollback"
    assert noisy["audit_weight"] < 0.5 and noisy["action"] == "accept"
    assert run("veto", gate, audit, memory)[0]["action"] == "accept"


@pytest.mark.parametrize("arm", ["adaptive", "static", "veto"])
def test_rounded_ties_and_gate_uncertainty(arm):
    assert run(arm, score(1e-11), score(1.0))[0]["action"] == "reject"
    assert run(arm, score(0.1), score(-1e-11))[0]["action"] == "accept"
    assert propose(arm, [], score(0.1 + 1e-11, 0.1))["accept"] is (arm == "static")


def test_rounded_rollback_tie_and_unconditional_updates():
    assert run("adaptive", score(0.2), score(-0.2 - 1e-11))[0]["action"] == "accept"
    assert run("always", score(-0.1), score(-0.2))[0]["action"] == "accept"


def test_replay_checks_entire_verdict_before_audit():
    gate = score(0.1)
    verdict = propose("adaptive", [], gate)
    untouched = deepcopy(verdict)
    for patch in ({"accept": 1}, {"reason": ""}, {"forecast": 0.0}, {"optimism": 0}, {"extra": 0}):
        with pytest.raises(ValueError, match="Preliminary"):
            close("adaptive", [], gate, {**verdict, **patch}, None)
    with pytest.raises(ValueError, match="Preliminary"):
        close("adaptive", [], score(0.2), verdict, score(0.0))
    close("adaptive", [], gate, verdict, score(-1.0))
    assert verdict == untouched


@pytest.mark.parametrize(
    "bad",
    [
        None,
        {},
        score(True),
        score(1),
        score(float("inf")),
        score(0.1, float("nan")),
        score(0.1, -1.0),
        {"gain": 0.1, "se": 0.0, "x": 1},
    ],
)
def test_invalid_observations_fail_in_every_position(bad):
    good = score(0.1)
    with pytest.raises(ValueError):
        propose("adaptive", [], bad)
    with pytest.raises(ValueError):
        propose("frozen", [{"gate": good, "audit": bad}], good)
    with pytest.raises(ValueError):
        run("always", good, bad)


def test_unknown_arm_and_malformed_history():
    with pytest.raises(ValueError):
        propose("base", [], score(0.1))
    for memory in (None, (), [None], [{"gate": score(0.1)}]):
        with pytest.raises(ValueError):
            propose("adaptive", memory, score(0.1))
