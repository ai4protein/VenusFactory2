"""Local and online deployments share a single physical GPU in a joint allocation."""
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path


@contextmanager
def worker_slot(queue, namespace, family):
    """Yield (can_claim, inherited_fds). Never hold a SQL transaction while waiting."""
    gate = os.environ.get("VENUS_SHARED_GPU_GATE")
    if family != "gpu" or not gate:
        yield True, ()
        return

    # Avoid lock traffic from idle workers on shared filesystems.
    with queue.connection() as c:
        pending = c.execute(
            """SELECT 1 FROM jobs WHERE namespace=? AND status='queued'
               AND resource='gpu' AND dispatch IS NOT NULL LIMIT 1""",
            (namespace,),
        ).fetchone()
    if not pending:
        yield False, ()
        return

    with Path(gate).open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False, ()
        else:
            # Keep the lock through exec if the supervising worker dies first.
            # Closing the final descriptor releases it, including on process death.
            yield True, (lock.fileno(),)
