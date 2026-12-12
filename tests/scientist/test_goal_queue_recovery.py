"""Durable goal checkpoints survive restarts and queue retention differences."""
import json

import pytest

from agent.science_goal import GoalSpec, GoalStore
from backend.scheduler import JobQueue
from backend.web_v2.science_goals import ScienceGoalService


@pytest.fixture
def service(tmp_path, monkeypatch):
    monkeypatch.setenv("WEBUI_V2_MODE", "local")
    monkeypatch.setenv("VENUS_JOB_QUEUE_ROOT", str(tmp_path / "queue"))
    monkeypatch.setenv("VENUS_WORKER_AUTOSTART", "0")
    return ScienceGoalService(state_root=tmp_path / "goals")


def prepare(service, session="owner", identity="a", *, status="started"):
    folder, meta = service.paths(session, identity * 32)
    folder.parent.mkdir(parents=True, exist_ok=True)
    spec = {"driver": "autonomous_research.v1", "objective": "Check table headers", "parameters": {}}
    meta.write_text(json.dumps({"session_id": session, "spec": spec, "created_at": 4, "status": status}))
    if status != "preparing":
        GoalStore.create(folder, GoalSpec(spec["objective"], ("report",)), service.profile())
    return folder


def reserve(folder, session="owner"):
    job_id, _ = JobQueue().enqueue(
        folder.parent.name, "scientist", "research", {}, "unit", session_key="chat:" + session,
        metadata={"session_id": session, "goal_id": folder.name, "goal_folder": str(folder)},
    )
    return job_id


@pytest.mark.parametrize("marker", [None, "{", '{"id":"missing"}'])
def test_queue_commit_precedes_marker_and_survives_api_restart(service, marker):
    folder = prepare(service)
    job_id = reserve(folder)
    if marker:
        (folder / "queue.json").write_text(marker)
    restarted = ScienceGoalService(state_root=service.state_root)
    [goal] = restarted.list("owner")
    assert goal["status"] == "active" and goal["worker_alive"]
    assert goal["queue"]["id"] == job_id and goal["queue"]["status"] == "queued"
    paused = restarted.control("owner", folder.name, "pause")
    assert paused["status"] == "paused" and not paused["worker_alive"]
    assert JobQueue().get(job_id)["status"] == "cancelled"


def test_expired_queue_row_preserves_checkpoint_and_recovers_once(service):
    folder = prepare(service)
    store = GoalStore(folder)
    store.mutate(lambda state: state.update(inflight={"index": 0}, usage={"model_calls": 2}))
    (folder / "queue.json").write_text('{"id":"expired"}')
    first = service.list("owner")[0]
    assert first["status"] == "interrupted" and first["queue"] is None
    assert first["usage"] == {"model_calls": 2} and len(first["cycles"]) == 1
    assert service.list("owner")[0]["cycles"] == first["cycles"]
    assert service.control("owner", folder.name, "cancel")["status"] == "cancelled"


def test_foreign_queue_marker_cannot_control_another_goal(service):
    folder = prepare(service)
    foreign = prepare(service, "other")
    other_job = reserve(foreign, "other")
    (folder / "queue.json").write_text(json.dumps({"id": other_job}))
    result = service.control("owner", folder.name, "cancel")
    assert result["status"] == "cancelled" and result["queue"] is None
    assert JobQueue().get(other_job)["status"] == "queued"


def test_abandoned_preparation_does_not_block_new_goal(service):
    folder = prepare(service, status="preparing")
    assert not service.has_unfinished_goal("owner")
    assert service.list("owner")[0]["status"] == "prepare_failed"
    assert service.metadata("owner", folder.name)[2]["status"] == "prepare_failed"


def test_completed_goal_history_survives_expired_queue_in_one_read(service, monkeypatch):
    for identity in ("a", "b"):
        folder = prepare(service, identity=identity)
        GoalStore(folder).mutate(lambda state: state.update(status="completed"))
        (folder / "queue.json").write_text('{"id":"expired"}')
    calls = []
    list_rows = JobQueue.list_rows

    def count(self, owner, *args, **kwargs):
        calls.append(owner)
        return list_rows(self, owner, *args, **kwargs)

    monkeypatch.setattr(JobQueue, "list_rows", count)
    goals = service.list("owner")
    assert len(goals) == 2 and all(g["status"] == "completed" and g["queue"] is None for g in goals)
    assert len(calls) == 1


@pytest.mark.parametrize(("checkpoint", "dispatch", "expected"), [
    ("paused", "queued", "queued"),
    ("interrupted", "running", "running"),
    ("waiting_for_input", "queued", "queued"),
    ("completed", "completed", "completed"),
    ("interrupted", "interrupted", "interrupted"),
    ("paused", None, "paused"),
    ("completed", None, "completed"),
])
def test_session_history_uses_one_current_dispatch(service, monkeypatch, checkpoint, dispatch, expected):
    from backend.web_v2.chat_api import sessions

    folder = prepare(service)
    GoalStore(folder).mutate(lambda state: state.update(status=checkpoint))
    monkeypatch.setattr(sessions, "goal_service", service)
    monkeypatch.setattr(service, "live", lambda *_: pytest.fail("redundant lease lookup"))
    calls = []

    class Queue:
        def latest_run(self, session_key):
            calls.append(session_key)
            if dispatch:
                return {"status": dispatch, "cancel_requested": False}

    row = sessions._history_row({"session_id": "owner", "status": "running"}, Queue())
    assert calls == ["chat:owner"]
    assert row["status"] == expected
    assert row["chat_mode"] == "science_expert"
