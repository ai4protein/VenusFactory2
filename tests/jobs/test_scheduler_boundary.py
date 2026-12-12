"""The same durable scheduler backs HTTP, MCP, PBS and agent callers."""
import ast
import asyncio
from importlib import import_module
from pathlib import Path
import subprocess
import sys

import pytest

from backend import scheduler
from backend.scheduler.commands import matches_supervisor

ROOT = Path(__file__).resolve().parents[2]
LEGACY = ("job_queue", "task_store", "queue_watch", "worker_slots", "worker_pool", "compute_access")


def test_consumers_only_use_the_shared_scheduler():
    offenders = []
    for base in ("src/agent", "mcp_tools", "backend/scheduler"):
        for path in (ROOT / base).rglob("*.py"):
            if "harness_archive" in path.parts or "vendor" in path.parts:
                continue
            for node in ast.walk(ast.parse(path.read_bytes(), filename=str(path))):
                if isinstance(node, ast.ImportFrom):
                    names = [f"{node.module}.{alias.name}" for alias in node.names]
                elif isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                else:
                    continue
                for name in names:
                    if name.startswith("backend.web_v2.") and (
                        base == "backend/scheduler" or name.split(".")[2] in LEGACY
                    ):
                        offenders.append((path.relative_to(ROOT), node.lineno, name))
                    if base != "backend/scheduler" and name.endswith("._held_slot"):
                        offenders.append((path.relative_to(ROOT), node.lineno, name))
    assert not offenders


def test_queue_can_be_imported_without_web_dependencies():
    subprocess.run([sys.executable, "-S", "-c", """
import sys
from backend.scheduler import JobQueue, resource_slot
from backend.scheduler.queue_watch import QueueWatch
assert not any(k.startswith(("backend.web_v2", "fastapi", "agent.", "mcp_tools")) for k in sys.modules)
"""], check=True, cwd=ROOT, timeout=15)


@pytest.mark.parametrize("previous,current", [
    ("job_queue", "scheduler.queue"), ("worker_pool", "scheduler.worker_pool"),
    ("task_store", "scheduler.task_store"), ("queue_watch", "scheduler.queue_watch"),
    ("worker_slots", "scheduler.worker_slots"), ("compute_access", "compute.admission"),
])
def test_old_and_new_modules_share_one_runtime(previous, current):
    assert import_module(f"backend.web_v2.{previous}") is import_module(f"backend.{current}")


def test_legacy_slot_and_new_api_share_owner_and_context(tmp_path, monkeypatch):
    from backend.web_v2 import job_queue

    monkeypatch.setenv("VENUS_JOB_QUEUE_ROOT", str(tmp_path / "queue"))
    monkeypatch.delenv("VENUS_QUEUE_JOB_ID", raising=False)

    async def run():
        assert scheduler.current_slot_id() is None
        async with job_queue.resource_slot("cpu", owner="a") as identity:
            assert scheduler.current_slot_id() == identity
            async with scheduler.resource_slot("cpu") as nested:
                assert nested == identity
                assert scheduler.JobQueue().get(identity, "a")["status"] == "running"
        assert scheduler.current_slot_id() is None
        assert scheduler.JobQueue().get(identity, "a")["status"] == "completed"

    asyncio.run(run())


@pytest.mark.parametrize("module", [b"backend.web_v2.worker_pool", b"backend.scheduler.worker_pool"])
def test_cleanup_only_matches_owned_supervisor_command(module):
    argv = [b"python", b"-m", module, b"supervise", b"pool", b""]
    assert matches_supervisor(argv, "pool")
    assert not matches_supervisor(argv, "other")
    assert not matches_supervisor([*argv[:-1], b"extra"], "pool")
    assert not matches_supervisor([b"python", b"tool.py", *argv[2:]], "pool")
    assert not matches_supervisor([*argv[:3], b"work", *argv[4:]], "pool")
