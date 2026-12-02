"""SC corrections may use reserved requests without increasing the episode cap."""
import json
from types import SimpleNamespace

import pytest

from agent.harness.autonomous_research import AutonomousResearch
from agent.harness.research_request_budget import request_ceiling


@pytest.mark.parametrize("role,initial,attempts", [
    ("SC", 13, 2), ("REVIEW", 13, 2), ("CB", 12, 1), ("PI", 12, 1),
    ("SC", 15, 1), ("REVIEW", 15, 1),
    ("PI", 9, 2), ("PI", 10, 1), ("CB", 10, 2), ("CB", 11, 1),
])
@pytest.mark.asyncio
async def test_role_repairs_use_only_their_remaining_real_requests(tmp_path, role, initial, attempts):
    relay = SimpleNamespace(calls=initial)
    observed = []
    original = {"objective": "Evaluate the supplied protein measurements"}

    async def consult(actual_role, context):
        assert actual_role == role
        assert context["objective"] == original["objective"]
        relay.calls += 1
        observed.append(context)
        if len(observed) == 1:
            return "malformed response"
        assert context["format_repair"]["previous_response"] == "malformed response"
        return '{"decision":"needs_revision"}'

    runner = AutonomousResearch(None, "unused", {}, consult=consult)
    pending = runner.structured(role, original, SimpleNamespace(budget=SimpleNamespace(model_calls=16)),
                                relay, tmp_path, json.loads)
    if attempts == 2:
        assert await pending == {"decision": "needs_revision"}
    else:
        with pytest.raises(ValueError):
            await pending
    assert len(observed) == attempts
    assert relay.calls == initial + attempts <= 16
    assert original == {"objective": "Evaluate the supplied protein measurements"}


@pytest.mark.asyncio
async def test_review_cannot_loop_on_malformed_responses_even_with_extra_budget(tmp_path):
    relay = SimpleNamespace(calls=0)

    async def consult(role, context):
        relay.calls += 1
        return "still invalid"

    runner = AutonomousResearch(None, "unused", {}, consult=consult)
    with pytest.raises(ValueError):
        await runner.structured("SC", {"objective": "Review evidence"},
                                SimpleNamespace(budget=SimpleNamespace(model_calls=64)),
                                relay, tmp_path, json.loads)
    assert relay.calls == 2
    assert request_ceiling("SC", 64) == request_ceiling("REVIEW", 64) == 64
    assert request_ceiling("PI", 64) == 59
    assert request_ceiling("CB", 64) == 60


@pytest.mark.parametrize("total,per_cycle,previous_status,spent,started", [
    (10, 6, None, 0, 2),  # two cycles use four calls each; two calls remain
    (5, 6, None, 0, 0),
    (10, 5, None, 0, 0),
    (10, 6, "interrupted", 8, 0),
    (10, 6, "waiting_for_input", 8, 0),
])
@pytest.mark.asyncio
async def test_scientist_reserves_full_cycle_before_calling_pi(
    tmp_path, monkeypatch, total, per_cycle, previous_status, spent, started,
):
    from agent.harness import Budget, ModelBinding, Profile
    from agent.harness.research_request_budget import MIN_EPISODE_CALLS
    from agent.science_goal import GoalSpec, GoalStore

    profile = Profile("science_expert", "expert-deepseek-harness",
                      ModelBinding("fixture", "mock", "https://example.org/v1"),
                      Budget(model_calls=per_cycle, tool_calls=8, wall_seconds=60))
    goal = GoalSpec("Validate the numerical fixture", ("fixture_review",),
                    max_cycles=5, model_calls=total, tool_calls=32, wall_seconds=120)
    folder = tmp_path / "goal"
    GoalStore.create(folder, goal, profile)
    store = GoalStore(folder)
    if previous_status:
        def save_previous_run(state):
            state["status"] = previous_status
            state["usage"]["model_calls"] = spent
        store.mutate(save_previous_run)
        store.resume()
    runner = AutonomousResearch(store, "unused", {}, tools=[])
    allocations = []

    async def episode(index, selected, state, prompt):
        allocations.append((index, selected.budget.model_calls))
        return {"status": "completed", "summary": "Scientific revision required",
                "progress": {}, "usage": {"model_calls": 4, "tool_calls": 0, "wall_seconds": 0.01}}

    monkeypatch.setattr(runner, "episode", episode)
    monkeypatch.setattr(runner, "evaluate", lambda state: {
        "criteria": {"fixture_review": {"passed": False, "evidence": []}},
    })
    result = await runner.run()
    assert allocations == [(index, per_cycle) for index in range(started)]
    assert result["status"] == "budget_exhausted"
    actual = spent + 4 * started
    assert result["usage"]["model_calls"] == actual
    assert len(result["cycles"]) == started and result["inflight"] is None
    assert result["events"][-1]["required_model_calls"] == MIN_EPISODE_CALLS
    assert result["events"][-1]["remaining_model_calls"] == total - actual
    assert result["events"][-1]["available_model_calls"] == min(per_cycle, total - actual)

    # A restarted worker cannot spend the residual requests or add a cycle.
    assert (await runner.run())["events"] == result["events"]
    assert len(allocations) == started
