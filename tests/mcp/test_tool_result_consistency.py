"""Tool result delivery across real SQLite running-to-terminal transitions."""
import json

import pytest

from backend.web_v2.job_queue import JobQueue
from mcp_tools.scheduler import client
from mcp_tools.scheduler.jobs import ToolJobs, save_json


@pytest.fixture
def queued_tool(tmp_path):
    queue = JobQueue(tmp_path / "queue")
    identity, _ = queue.enqueue(
        "owner-a", "mcp:cpu_analysis", "cpu", {"fixture": True}, "result-race-fixture",
        metadata={"tool": "fixture_analysis", "category": "cpu_analysis"},
    )
    claimed = queue.claim_next("result-race-fixture", "cpu")
    assert claimed and claimed["id"] == identity
    jobs = ToolJobs(queue)
    number = jobs.records.register("mcp", identity, "owner-a", "mcp:cpu_analysis", "fixture_analysis", claimed["created"])
    return queue, jobs, claimed, number["job_number"]


@pytest.mark.asyncio
@pytest.mark.parametrize("terminal,is_error", [("completed", False), ("failed", True)])
async def test_completion_between_status_reads_delivers_persisted_result(queued_tool, monkeypatch, terminal, is_error):
    queue, jobs, claimed, _ = queued_tool
    result = {"value": json.dumps({"status": "error" if is_error else "success", "value": 7}), "is_error": is_error}
    with monkeypatch.context() as patch:
        metadata = jobs.records.metadata

        def finish_after_snapshot(*args):
            # The queue snapshot is already running. A concurrent worker saves
            # its result and finishes before display metadata is attached.
            save_json(queue.files(claimed["id"]) / "mcp-result.json", result)
            queue.finish(claimed["id"], terminal, lease=claimed["lease"])
            return metadata(*args)

        patch.setattr(jobs.records, "metadata", finish_after_snapshot)
        running = jobs.get(claimed["id"], "owner-a")
        assert running["status"] == "running" and "result" not in running
    observed = jobs.get(claimed["id"], "owner-a")
    assert observed["status"] == terminal
    assert observed.get("result") == result
    # The normal client should receive the tool value without another submit,
    # poll or speculative rerun (including explicit tool-level failures).
    assert await client.wait(observed, "owner-a") == result["value"]


def test_prewritten_result_is_not_exposed_while_worker_is_running(queued_tool):
    queue, jobs, claimed, _ = queued_tool
    save_json(queue.files(claimed["id"]) / "mcp-result.json", {"value": {"value": 7}, "is_error": False})
    observed = jobs.get(claimed["id"], "owner-a")
    assert observed["status"] == "running" and "result" not in observed


@pytest.mark.asyncio
@pytest.mark.parametrize("terminal", ["failed", "cancelled", "completed"])
async def test_terminal_job_without_result_is_an_explicit_failure(queued_tool, terminal):
    queue, jobs, claimed, _ = queued_tool
    queue.finish(claimed["id"], terminal, lease=claimed["lease"])
    observed = jobs.get(claimed["id"], "owner-a")
    assert observed["status"] == terminal
    assert "value" not in observed.get("result", {})
    with pytest.raises(RuntimeError):
        await client.wait(observed, "owner-a")


@pytest.mark.parametrize("use_job_number", [False, True])
def test_another_owner_cannot_read_a_ready_result(queued_tool, use_job_number):
    queue, jobs, claimed, number = queued_tool
    save_json(queue.files(claimed["id"]) / "mcp-result.json", {"value": {"private": True}, "is_error": False})
    queue.finish(claimed["id"], "completed", lease=claimed["lease"])
    with pytest.raises(FileNotFoundError):
        jobs.get(number if use_job_number else claimed["id"], "owner-b")


def test_list_jobs_leaves_results_on_disk(tmp_path, monkeypatch):
    from pathlib import Path
    from backend.web_v2.job_queue import JobQueue
    from mcp_tools.scheduler.jobs import ToolJobs, save_json

    queue = JobQueue(tmp_path / 'queue')
    jobs = ToolJobs(queue)
    identity = queue.submit('alice', 'mcp:platform_help',
                            metadata={'tool': 'query_platform_manual', 'category': 'platform_help'})
    result = queue.files(identity) / 'mcp-result.json'
    save_json(result, {'value': {'guide': 'Getting started'}})
    queue.finish(identity, 'completed')
    expected = jobs.get(identity, 'alice')
    expected.pop('result')
    read_text = Path.read_text

    def metadata_only(path, *args, **kwargs):
        assert path != result, 'Listing jobs must not parse their tool output'
        return read_text(path, *args, **kwargs)

    monkeypatch.setattr(Path, 'read_text', metadata_only)
    assert jobs.list('alice') == [expected]
    assert jobs.list('bob') == []

def test_list_selects_tool_jobs_before_limit_and_reads_one_snapshot(tmp_path, monkeypatch):
    from contextlib import contextmanager

    queue = JobQueue(tmp_path / "queue")
    jobs = ToolJobs(queue)
    spec = {"tool": "query_platform_manual", "category": "platform_help"}
    older = queue.submit("alice", "mcp:platform_help", metadata=spec)
    newer = queue.submit("alice", "mcp:platform_help", metadata=spec, priority=2)
    queue.submit("bob", "mcp:platform_help", metadata=spec, priority=5)
    for _ in range(100):
        identity = queue.submit("alice", "model")
        queue.finish(identity, "completed")

    # Include legacy jobs without an index entry; retain the same VF number
    # on all subsequent reads. Positions are global within the resource.
    first = jobs.list("alice")
    assert [r["id"] for r in first] == [newer, older]
    assert [r["position"] for r in first] == [2, 3]
    assert all(jobs.get(r["job_number"], "alice") == r for r in first)
    with pytest.raises(FileNotFoundError):
        jobs.get(first[0]["job_number"], "bob")

    connections = []
    connect = queue.connection

    @contextmanager
    def count_connections(write=False):
        connections.append(write)
        with connect(write) as db:
            yield db

    monkeypatch.setattr(queue, "connection", count_connections)
    assert jobs.list("alice") == first
    assert connections == [False, True, False]
    assert not queue.files(newer, create=False).exists()

    number = first[0]["job_number"]
    with pytest.raises(FileNotFoundError):
        jobs.cancel(number, "bob")
    assert jobs.cancel(number, "alice")["status"] == "cancelled"
    other = queue.submit("alice", "non-tool")
    with pytest.raises(FileNotFoundError):
        jobs.cancel(other, "alice")
    assert queue.get(other, "alice")["status"] == "queued"

    queue.finish(older, "completed")
    connections.clear()
    assert len(jobs.list("alice")) == 2
    assert connections == [False, False]
    connections.clear()
    assert jobs.list("empty") == []
    assert connections == [False]
