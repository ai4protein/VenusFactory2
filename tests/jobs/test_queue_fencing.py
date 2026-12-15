"""Nested queue slots and expired leases must not re-admit cancelled or failed work."""
import asyncio
import os

import pytest

from backend.scheduler.queue import JobQueue, QueueCancelled, resource_slot
from backend.scheduler.task_store import LeaseLost
from backend.scheduler.worker_pool import QueuedProcess


@pytest.fixture
def queue(tmp_path, monkeypatch):
    monkeypatch.setenv("VENUS_JOB_QUEUE_ROOT", str(tmp_path / "queue"))
    monkeypatch.setenv("VENUS_QUEUE_CPU_SLOTS", "1")
    monkeypatch.delenv("VENUS_QUEUE_JOB_ID", raising=False)
    monkeypatch.delenv("VENUS_QUEUE_OWNER", raising=False)
    return JobQueue()


@pytest.mark.asyncio
async def test_nested_missing_input_propagates_without_second_slot(queue):
    async with resource_slot("cpu", owner="alice") as first:
        async with asyncio.timeout(2):
            with pytest.raises(FileNotFoundError, match="missing input"):
                async with resource_slot("cpu", owner="alice") as second:
                    assert first == second
                    raise FileNotFoundError("missing input")
        assert [row["id"] for row in queue.list("alice")] == [first]
    assert queue.public(first, "alice")["status"] == "completed"


@pytest.mark.asyncio
async def test_nested_cancelled_slot_never_executes_more_work(queue):
    async with resource_slot("cpu", owner="alice") as first:
        queue.cancel(first, "alice")
        with pytest.raises(QueueCancelled):
            async with resource_slot("cpu", owner="alice"):
                pytest.fail("A cancelled task unexpectedly resumed")
    assert queue.public(first, "alice")["status"] == "cancelled"


def claimed(queue):
    identity, _ = queue.enqueue("alice", "test", "cpu", {"command": ["unused"]}, "unit")
    return identity, queue.claim_next("unit", "cpu")["lease"]


def test_cancel_wins_race_with_clean_process_exit(queue):
    identity, lease = claimed(queue)
    queue.cancel(identity, "alice")
    queue.finish(identity, "completed", "Completed", 0, lease=lease)
    row = queue.public(identity, "alice")
    assert row["status"] == "cancelled"
    assert row["message"] == "Cancelled"
    assert QueuedProcess(queue, identity).poll() != 0
    assert '"message":"Cancelled"' in queue.events(identity, "alice")[-1]["frame"]


@pytest.mark.parametrize("operation", ["heartbeat", "event", "attach", "finish"])
def test_expired_worker_cannot_mutate_task_before_watchdog_recovery(queue, operation):
    identity, lease = claimed(queue)
    with queue.connection(True) as connection:
        connection.execute("UPDATE jobs SET lease_until=1 WHERE id=?", (identity,))
    with pytest.raises(LeaseLost):
        if operation == "heartbeat":
            queue.heartbeat(identity, lease)
        elif operation == "event":
            queue.append_frame(identity, "data: late\n\n", lease=lease)
        elif operation == "attach":
            queue.attach_child(identity, lease, os.getpid())
        else:
            queue.finish(identity, "completed", lease=lease)


def test_live_dispatch_rejects_an_event_without_its_lease(queue):
    identity, lease = claimed(queue)
    with pytest.raises(LeaseLost):
        queue.append_frame(identity, "data: no lease\n\n")
    queue.finish(identity, "completed", lease=lease)


@pytest.mark.parametrize(("status", "code", "expected"), [
    ("completed", 0, 0), ("cancelled", 0, 1), ("failed", 0, 1), ("interrupted", 0, 1),
    ("failed", 12, 12), ("paused", 0, 0), ("waiting_for_input", 0, 0),
])
def test_queued_process_respects_final_state(queue, status, code, expected):
    identity, lease = claimed(queue)
    process = QueuedProcess(queue, identity)
    assert process.poll() is None
    queue.finish(identity, status, exit_code=code, lease=lease)
    assert process.poll() == process.wait(timeout=0) == expected


def claim_child(queue):
    parent = queue.submit("alice", "parent", "research")
    queue.bind(parent)
    assert queue.claim(parent)
    spec = {"command": ["unused"], "environment": {}, "credential_refs": [], "cwd": str(queue.root)}
    identity, _ = queue.enqueue("alice", "child", "cpu", spec, "unit", metadata={"parent_job": parent})
    row = queue.claim_next("unit", "cpu")
    assert row["id"] == identity
    return parent, row


@pytest.mark.parametrize("during_wait", [False, True])
def test_cancelled_parent_fences_child_before_spawn(queue, monkeypatch, during_wait):
    from backend.scheduler import worker_pool as pool

    parent, row = claim_child(queue)
    if during_wait:
        row["dispatch"]["leases"] = [str(queue.root / "input.lock")]
        attempted = False
        def blocked(*args):
            nonlocal attempted
            if attempted:
                pytest.fail("worker kept waiting after cancellation")
            attempted = True
            queue.cancel(parent, "alice")
            raise BlockingIOError
        monkeypatch.setattr(pool.fcntl, "flock", blocked)
    else:
        queue.cancel(parent, "alice")
    monkeypatch.setattr(pool.subprocess, "Popen", lambda *a, **kw: pytest.fail("launched after cancellation"))
    pool.execute(queue, row)
    assert queue.get(row["id"])["status"] == "cancelled"


def test_parent_stopping_during_spawn_prevents_attachment(queue):
    parent, row = claim_child(queue)
    queue.cancel(parent, "alice")
    with pytest.raises(LeaseLost):
        queue.attach_child(row["id"], row["lease"], os.getpid())
    assert "_child" not in queue.get(row["id"])["metadata"]


def test_cancelled_parent_wins_final_child_completion(queue):
    parent, row = claim_child(queue)
    queue.cancel(parent, "alice")
    queue.finish(row["id"], "completed", exit_code=0, lease=row["lease"])
    assert queue.get(row["id"])["status"] == "cancelled"


@pytest.mark.parametrize("reason", ["cancel", "parent", "worker_lost", "preflight_failed"])
def test_tool_input_retired_on_terminal_commit(queue, reason):
    parent = queue.submit("alice", "parent", "research")
    queue.bind(parent)
    assert queue.claim(parent)
    folder = queue.root / "mcp-inputs"
    folder.mkdir()
    private = folder / ("a" * 32 + ".json")
    other = folder / ("b" * 32 + ".json")
    for path in (private, other):
        path.write_text("{}")
    dispatch = {"command": ["python", "-u", "-m", "mcp_tools.scheduler.worker", str(private)]}
    identity, _ = queue.enqueue("alice", "mcp:query", "cpu", dispatch, "unit", metadata={"parent_job": parent})
    if reason == "cancel":
        with pytest.raises(FileNotFoundError):
            queue.cancel(identity, "bob")
        assert private.exists()
        queue.cancel(identity, "alice")
    elif reason == "parent":
        with pytest.raises(RuntimeError, match="rollback"):
            with queue.connection(True) as connection:
                connection.execute("UPDATE jobs SET cancel_requested=1 WHERE id=?", (parent,))
                queue._recover(connection)
                raise RuntimeError("rollback")
        assert private.exists()
        assert queue.get(identity)["status"] == "queued"
        queue.cancel(parent, "alice")
        assert queue.get(identity)["status"] == "cancelled"
    elif reason == "worker_lost":
        assert queue.claim_next("unit", "cpu")["id"] == identity
        with queue.connection(True) as connection:
            connection.execute("UPDATE jobs SET pid=NULL, token=NULL, lease_until=1 WHERE id=?", (identity,))
        assert queue.get(identity)["status"] == "interrupted"
    else:
        queue.finish(identity, "failed")
    assert not private.exists()
    assert other.exists()


@pytest.mark.parametrize("case", ["directory_link", "outside", "not_uuid", "different_worker"])
def test_cleanup_ignores_unrelated_paths(queue, tmp_path, case):
    from backend.compute.job_policy import discard_tool_input
    import json

    folder = queue.root / "mcp-inputs"
    if case == "directory_link":
        folder.symlink_to(tmp_path, target_is_directory=True)
    elif case == "outside":
        folder = tmp_path
    else:
        folder.mkdir()
    target = folder / ("other.json" if case == "not_uuid" else "b" * 32 + ".json")
    target.write_text("{}")
    worker = "other" if case == "different_worker" else "mcp_tools.scheduler.worker"
    discard_tool_input(queue.root, json.dumps({"command": ["python", "-u", "-m", worker, str(target)]}))
    assert target.exists()
