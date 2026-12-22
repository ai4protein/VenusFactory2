"""Synthetic title-screening observations. No bibliographic records or labels required."""

from collections import Counter
from copy import deepcopy

import numpy as np
import pytest

from agent.scientist.review_study import policy


def block(seed):
    rng = np.random.default_rng(seed)
    design = rng.normal(size=(12, 6))
    design[:, 1] = 1.0
    design[:, 2] = design[:, 0]
    y = (design[:, 0] + design[:, 3] > 0).astype(float)
    cluster = np.repeat(np.arange(4), 3)
    return design, y, cluster, np.bincount(cluster)


def donors():
    return {
        name: {
            "calibration": block(offset),
            "rounds": [
                {phase: block(offset + 3 * i + j) for j, phase in enumerate(("learn", "gate", "audit"), 1)}
                for i in range(4)
            ],
        }
        for name, offset in (("one", 0), ("two", 100))
    }


def test_search_is_replayable_and_uses_a_continuous_tape():
    state, calibration = policy.founder(), block(42)
    result = policy.search(state, calibration, "sample/1")
    assert result == policy.search(state, calibration, "sample/1")
    assert result["candidates"] != policy.search(state, calibration, "sample/2")["candidates"]
    assert np.unique(result["candidates"], axis=0).shape == (8, 5)
    assert len(set(result["probes"])) == len(result["probes"]) == 4
    assert result["trials"] == [[0.0] * 5] + [result["candidates"][i] for i in result["probes"]]
    assert result["program"] == result["trials"][result["selected"]]
    assert state == policy.founder()


def test_failed_probes_change_distribution_exploration_and_selection():
    bad, good = donors(), donors()
    for sources, labels in ((bad, [0.0, 1.0]), (good, [1.0, 1.0])):
        for data in sources.values():
            # Constant 0.5 baseline minimizes Brier loss on balanced outcomes.
            design, y, _, _ = data["rounds"][0]["learn"]
            design[:] = 0.0
            design[:, 1] = 1.0
            y[:] = labels * 6
    parent = policy.founder()
    failed, history = policy.learn(parent, bad, 0, "feedback")
    mixed, other = policy.learn(parent, good, 0, "feedback")
    assert all(max(row["learn_points"]) < 0 for row in history.values())
    assert any(max(row["learn_points"]) > 0 for row in other.values())
    assert all(history[k]["trials"] == other[k]["trials"] for k in history)
    assert failed["explore"] > mixed["explore"]
    assert failed["gram"] == mixed["gram"]
    for field in ("center", "scale", "rhs"):
        assert failed[field] != mixed[field]
    calibration = bad["one"]["calibration"]
    first = policy.search(failed, calibration, "next")
    second = policy.search(mixed, calibration, "next")
    assert first["candidates"] != second["candidates"]
    assert first["predicted_points"] != second["predicted_points"]
    assert parent == policy.founder()


def test_train_restores_full_policy_but_retains_error_history(monkeypatch):
    compare, propose = policy.compare, policy.propose
    timeline, records = [], []
    gains = {"gate": [0.15, 0.2, 0.05, 0.1], "audit": [0.15, -0.4, 0.05, 0.1]}

    def scripted_compare(sources, generation, paired, phase):
        timeline.append(phase)
        _, details = compare(sources, generation, paired, phase)
        return {"gain": gains[phase][generation], "se": 0.0}, details

    def record_gate(arm, memory, gate):
        timeline.append("propose")
        records.append(deepcopy(memory))
        return propose(arm, memory, gate)

    monkeypatch.setattr(policy, "compare", scripted_compare)
    monkeypatch.setattr(policy, "propose", record_gate)
    states, history = policy.train("adaptive", donors(), "chronology")
    assert timeline == ["gate", "propose", "audit"] * 4
    assert [step["final"]["action"] for step in history] == ["accept", "rollback", "reject", "reject"]
    assert states[0] == policy.founder()
    assert states[1] == history[0]["child"] != states[0]
    for i, step in enumerate(history):
        assert states[i] == step["parent"] != step["child"]
        assert states[i + 1] == step["deployed"] == states[1]
        assert records[i] == [
            {phase: {"gain": values[j], "se": 0.0} for phase, values in gains.items()} for j in range(i)
        ]
    assert history[2]["provisional"]["optimism"] == pytest.approx(0.2)
    assert history[3]["provisional"]["optimism"] == pytest.approx(0.15)


def test_future_feedback_does_not_change_earlier_generations():
    future = donors()
    for data in future.values():
        for step in data["rounds"][2:]:
            for _, y, _, _ in step.values():
                y[:] = 1 - y
    states, history = policy.train("always", donors(), "future")
    changed, changed_history = policy.train("always", future, "future")
    assert states[:3] == changed[:3]
    assert history[:2] == changed_history[:2]
    assert states[3] != changed[3]


@pytest.mark.parametrize("arm", ["adaptive", "veto", "static", "always", "frozen"])
def test_equal_program_evaluations_and_paired_tapes(monkeypatch, arm):
    sources = donors()
    costs = Counter()
    losses = policy.losses

    def metered(data, programs):
        costs[id(data)] += len(programs)
        return losses(data, programs)

    monkeypatch.setattr(policy, "losses", metered)
    states, history = policy.train(arm, sources, "budget")
    assert len(states) == 5 and len(history) == 4
    expected = {}
    for name, data in sources.items():
        # Four generations, one learning search and two verification searches.
        expected[id(data["calibration"])] = 4 * 3 * 5
        for i, step in enumerate(data["rounds"]):
            expected.update({id(step["learn"]): 5, id(step["gate"]): 2, id(step["audit"]): 2})
            incumbent, child = history[i]["paired"][name]
            assert incumbent["key"] == child["key"]
            assert incumbent["key"] != history[i]["learn"][name]["key"]
    assert costs == expected
