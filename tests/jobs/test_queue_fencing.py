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
