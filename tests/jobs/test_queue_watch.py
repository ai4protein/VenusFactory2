"""Fault injection uses a private queue, a temporary folder and tiny marker commands."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import signal
import sys
import time

import pytest

from backend.web_v2 import worker_pool as pool
from backend.web_v2.job_queue import JobQueue, launch, process_token, stop_process_tree
from backend.web_v2.queue_watch import QueueWatch, reconcile


@pytest.fixture
def queue(tmp_path, monkeypatch):
    monkeypatch.setenv("WEBUI_V2_MODE", "local")
    monkeypatch.setenv("VENUS_JOB_QUEUE_ROOT", str(tmp_path / "jobs"))
    monkeypatch.setenv("VENUS_WORKER_AUTOSTART", "1")
    monkeypatch.setenv("VENUS_WORKER_IDLE_TIMEOUT", "1")
    for family in ("CPU", "GPU", "API", "RESEARCH"):
        monkeypatch.setenv("VENUS_WORKERS_" + family, "1")
    for name in ("VENUS_QUEUE_JOB_ID", "VENUS_QUEUE_OWNER", "VENUS_QUEUE_LEASE_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    q = JobQueue()
    yield q
    for record in q.root.glob("pools/*/supervisor.json"):
        try:
            task = json.loads(record.read_text())
        except FileNotFoundError:
            continue
        stop_process_tree(task["pid"], task["token"])


def wait_until(check, timeout=30):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if check():
            return
        time.sleep(0.05)
    pytest.fail("queue did not settle")


def marker(q, path, key):
    code = "from pathlib import Path; import sys; Path(sys.argv[1]).open('a').write('ok\\n')"
    return launch([sys.executable, "-c", code, str(path)], owner="test", kind="test", queue=q,
                  request_key=key, request_hash=key)


def pending(queue, tmp_path, monkeypatch, key="first"):
    with monkeypatch.context() as state:
        state.setattr(pool, "_ensure_pool_locked", lambda *args: None)
        identity, process = marker(queue, tmp_path / key, key)
    with queue.connection(True) as c:
        c.execute("UPDATE jobs SET created=created-60 WHERE id=?", (identity,))
    return identity, process


def test_pending_command_survives_submitter_loss_without_resubmission(queue, tmp_path, monkeypatch):
    identity, process = pending(queue, tmp_path, monkeypatch)
    with ThreadPoolExecutor(4) as readers:
        assert all(readers.map(lambda _: reconcile(queue), range(4)))
    assert process.wait(30) == 0
    assert queue.get(identity)["attempt"] == 1
    assert (tmp_path / "first").read_text().splitlines() == ["ok"]


def test_incompatible_queue_head_does_not_starve_compatible_work(queue, tmp_path, monkeypatch):
    with monkeypatch.context() as old:
        old.setenv("VF_TEST_CREDENTIAL", "temporary")
        first, _ = pending(queue, tmp_path, old)
    second, process = pending(queue, tmp_path, monkeypatch, "second")
    assert reconcile(queue)
    assert process.wait(30) == 0
    assert queue.get(first)["status"] == "interrupted"
    assert queue.get(first)["attempt"] == 0
    assert not (tmp_path / "first").exists()
    assert queue.get(second)["status"] == "completed"


def test_dedicated_worker_mode_does_not_let_api_start_a_pool(queue, tmp_path, monkeypatch):
    monkeypatch.setenv("VENUS_WORKER_AUTOSTART", "0")
    identity, process = pending(queue, tmp_path, monkeypatch)
    assert not reconcile(queue)
    assert queue.get(identity)["status"] == "queued"
    assert not list(queue.root.glob("pools/*/supervisor.json"))
    assert reconcile(queue, dedicated=True)
    assert process.wait(30) == 0
    assert queue.get(identity)["attempt"] == 1


def test_command_cache_failure_does_not_duplicate_submission(queue, tmp_path, monkeypatch):
    original = os.replace

    def unavailable(src, dst):
        if Path(dst).name == "command.json":
            raise OSError("cache unavailable")
        return original(src, dst)

    monkeypatch.setattr(os, "replace", unavailable)
    first, proc = marker(queue, tmp_path / "calls", "request")
    other, _ = marker(queue, tmp_path / "calls", "request")
    assert first == other
    assert proc.wait(30) == 0
    assert (tmp_path / "calls").read_text().splitlines() == ["ok"]


def test_supervisor_loss_preserves_live_lease_and_drains_queue(queue, tmp_path, monkeypatch):
    monkeypatch.setenv("VENUS_QUEUE_CPU_SLOTS", "1")
    release = tmp_path / "release"
    code = ("import sys, time; from pathlib import Path\n"
            "while not Path(sys.argv[1]).exists(): time.sleep(.05)")
    running, first = launch([sys.executable, "-c", code, str(release)], owner="test",
                            kind="test", queue=queue, timeout=40)
    wait_until(lambda: queue.get(running)["metadata"].get("_child"))
    second, waiting = marker(queue, tmp_path / "second", "second")
    record = queue.root / "pools" / queue.get(running)["namespace"] / "supervisor.json"
    supervisor = json.loads(record.read_text())
    assert process_token(supervisor["pid"]) == supervisor["token"]
    os.kill(supervisor["pid"], signal.SIGKILL)
    wait_until(lambda: not pool.supervisor_alive(record.parent))
    monkeypatch.setattr("backend.web_v2.queue_watch.START_GRACE", 0)
    assert reconcile(queue)
    assert queue.get(second)["status"] == "queued"
    release.touch()
    assert first.wait(30) == waiting.wait(30) == 0
    assert queue.get(running)["attempt"] == queue.get(second)["attempt"] == 1
    assert (tmp_path / "second").read_text().splitlines() == ["ok"]


def test_readiness_expires_and_recovers_without_an_http_write(queue, monkeypatch):
    watch = QueueWatch()
    assert not watch.ready()
    watch.tick()
    assert watch.ready()
    watch.last_ok -= 90
    assert not watch.ready()
    with monkeypatch.context() as state:
        state.setattr("backend.web_v2.queue_watch.reconcile", lambda *a, **k: False)
        watch.tick()
        assert not watch.ready()
    watch.tick()
    assert watch.ready()


def test_joint_gpu_gate_does_not_claim_while_another_mode_uses_it(queue, tmp_path, monkeypatch):
    from backend.web_v2.worker_slots import worker_slot

    monkeypatch.setenv("VENUS_SHARED_GPU_GATE", str(tmp_path / "device.lock"))
    other = JobQueue(tmp_path / "local")
    for q in (queue, other):
        q.enqueue("alice", "example", "gpu", {"command": ["test"]}, "testing")
    with worker_slot(queue, "testing", "gpu") as (allowed, fds):
        assert allowed and len(fds) == 1
        with worker_slot(other, "testing", "gpu") as (allowed, _):
            assert not allowed
        assert other.list("alice")[0]["status"] == "queued"
        with worker_slot(other, "testing", "cpu") as (allowed, fds):
            assert allowed and not fds
    with worker_slot(other, "testing", "gpu") as (allowed, _):
        assert allowed
