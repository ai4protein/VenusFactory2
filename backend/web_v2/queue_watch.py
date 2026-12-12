"""Reconcile durable queue state even when no new client requests arrive."""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import time

from .job_queue import JobQueue
from .worker_pool import _ensure_pool_locked, pool_guard, recovery_scope, supervisor_alive

LOG = logging.getLogger(__name__)
INTERVAL = 5
START_GRACE = 10
STALE_AFTER = 45


def _reject(c, q, identity, reason):
    # Never overwrite a claim that won the race with the watchdog.
    changed = c.execute(
        """UPDATE jobs SET status='interrupted',finished=?,message=?
           WHERE id=? AND status='queued' AND dispatch IS NOT NULL""",
        (time.time(), reason, identity),
    ).rowcount
    if changed:
        q._event(c, identity, "run", {"run_id": identity, "status": "interrupted", "message": reason})


def _compatible(row, env):
    try:
        spec = json.loads(row["dispatch"])
        return (row["attempt"] == 0 and isinstance(spec, dict)
                and spec.get("environment", {}).get("WEBUI_V2_MODE", env.get("WEBUI_V2_MODE"))
                == env.get("WEBUI_V2_MODE")
                and spec.get("recovery_scope") == recovery_scope(env, spec["credential_refs"]))
    except (AttributeError, KeyError, TypeError, ValueError):
        return False


def _repair(q, namespace, env, folder):
    """Hold the same admission lock as submit_command and retire_idle_pool."""
    if supervisor_alive(folder):
        return True
    with q.connection() as c:
        rows = c.execute(
            "SELECT id,attempt,dispatch FROM jobs WHERE namespace=? AND status='queued' AND dispatch IS NOT NULL",
            (namespace,),
        ).fetchall()
    if not rows:
        return True
    rejected = {r["id"] for r in rows if not _compatible(r, env)}
    if rejected:
        with q.connection(True) as c:
            for identity in rejected:
                _reject(c, q, identity, "Execution environment changed. Review and resubmit the job.")
        LOG.warning("Interrupted %d queued jobs without a compatible execution environment", len(rejected))
    if len(rejected) == len(rows):
        return True
    _ensure_pool_locked(q, namespace, env, folder)
    LOG.info("Started a replacement queue supervisor for pending work")
    return True


def reconcile(q, *, dedicated=False):
    """Check database writability and recover expired leases without any HTTP traffic."""
    env = dict(os.environ, VENUS_JOB_QUEUE_ROOT=str(q.root))
    automatic = env.get("VENUS_WORKER_AUTOSTART", "1") == "1"
    with q.connection(True) as c:
        q._recover(c)
        waiting = c.execute(
            """SELECT namespace,MIN(created) AS oldest FROM jobs
               WHERE status='queued' AND dispatch IS NOT NULL GROUP BY namespace"""
        ).fetchall()
    healthy = True
    for row in waiting:
        namespace = row["namespace"]
        if not re.fullmatch(r"[a-f0-9]{24}", namespace or ""):
            # Never use untrusted queue metadata as a path.
            with q.connection(True) as c:
                for item in c.execute(
                    "SELECT id FROM jobs WHERE namespace IS ? AND status='queued' AND dispatch IS NOT NULL",
                    (namespace,),
                ).fetchall():
                    _reject(c, q, item["id"], "Unknown worker pool. Review and resubmit the job.")
            continue
        if not dedicated and time.time() - row["oldest"] < START_GRACE:
            continue
        if supervisor_alive(q.root / "pools" / namespace):
            continue
        if not dedicated and not automatic:
            healthy = False
            continue
        try:
            with pool_guard(q, namespace) as folder:
                _repair(q, namespace, env, folder)
        except (OSError, RuntimeError):
            LOG.exception("Could not restore a worker pool")
            healthy = False
    return healthy


class QueueWatch:
    """Keep readiness cheap and bounded even when the database is busy."""

    def __init__(self):
        self.queue = None
        self.last_ok = None
        self.healthy = False

    def tick(self, dedicated=False):
        try:
            if self.queue is None:
                self.queue = JobQueue()
            self.healthy = reconcile(self.queue, dedicated=dedicated)
            if self.healthy:
                self.last_ok = time.monotonic()
        except Exception:
            self.healthy = False
            LOG.exception("Queue maintenance failed; will retry")

    def ready(self):
        return self.healthy and self.last_ok is not None and time.monotonic() - self.last_ok < STALE_AFTER

    async def run(self):
        while True:
            await asyncio.to_thread(self.tick)
            await asyncio.sleep(INTERVAL)
