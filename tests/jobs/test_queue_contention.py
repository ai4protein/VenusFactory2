"""Regression tests for scheduler reads, first boot and event consistency."""
from concurrent.futures import ThreadPoolExecutor
import sqlite3
import subprocess
import sys

import pytest

from backend.web_v2.job_queue import JobQueue
from backend.web_v2.task_store import LeaseLost


def enqueue(queue, *, namespace='test', resource='cpu', owner='user'):
    return queue.enqueue(owner, 'demo', resource, {'command': ['unused']}, namespace)[0]


def test_idle_workers_and_terminal_reads_never_request_a_write_lock(tmp_path, monkeypatch):
    q = JobQueue(tmp_path)
    done = enqueue(q)
    q.finish(done, 'completed')
    job = enqueue(q)
    lease = q.claim_next('test', 'cpu')['lease']
    enqueue(q, namespace='other')
    enqueue(q, resource='api:demo')
    statements = []
    connect = sqlite3.connect

    def traced(*args, **kw):
        conn = connect(*args, **kw)
        conn.set_trace_callback(statements.append)
        return conn

    monkeypatch.setattr(sqlite3, 'connect', traced)
    reader = JobQueue(tmp_path)
    assert reader.get(done, 'user')['status'] == 'completed'
    with pytest.raises(FileNotFoundError):
        reader.get(done, 'someone-else')
    assert reader.claim_next('test', 'cpu') is None
    assert reader.claim_next('missing', 'api') is None
    assert reader.execution_cancelled(job, lease) is False
    assert not any(sql.upper().startswith(('BEGIN IMMEDIATE', 'UPDATE ', 'CREATE ', 'ALTER ')) for sql in statements)
    assert reader.claim_next('test', 'api')['resource'] == 'api:demo'


def test_cancelled_parent_and_stale_leases(tmp_path):
    q = JobQueue(tmp_path)
    parent = enqueue(q, resource='research')
    parent_lease = q.claim_next('test', 'research')['lease']
    child = enqueue(q)
    lease = q.claim_next('test', 'cpu')['lease']
    assert not q.execution_cancelled(child, lease, parent)
    with pytest.raises(LeaseLost):
        q.execution_cancelled(child, 'stale')
    assert q.execution_cancelled(child, lease, 'missing')
    q.cancel(parent)
    assert q.execution_cancelled(child, lease, parent)
    q.finish(parent, 'cancelled', lease=parent_lease)
    assert q.execution_cancelled(child, lease, parent)
    assert not q.execution_cancelled(child, lease)
    q.cancel(child)
    assert q.execution_cancelled(child, lease)
    q.finish(child, 'cancelled', lease=lease)
    with pytest.raises(LeaseLost):
        q.execution_cancelled(child, lease)


def test_expired_lease_is_fenced_before_recovery(tmp_path):
    q = JobQueue(tmp_path)
    job = enqueue(q)
    lease = q.claim_next('test', 'cpu')['lease']
    with q.connection(True) as conn:
        conn.execute('UPDATE jobs SET lease_until=1 WHERE id=?', (job,))
    with pytest.raises(LeaseLost):
        q.execution_cancelled(job, lease)


def test_queued_cancellation_is_replayed_exactly_once(tmp_path):
    q = JobQueue(tmp_path)
    job = enqueue(q)
    cursor = q.events(job, 'user')[-1]['seq']
    with pytest.raises(FileNotFoundError):
        q.cancel(job, 'other')
    assert not q.events(job, 'user', cursor)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda _: q.cancel(job, 'user'), range(8)))
    events = JobQueue(tmp_path).events(job, 'user', cursor)
    assert len(events) == 1
    assert '"status":"cancelled"' in events[0]['frame']
    assert q.claim_next('test', 'cpu') is None


def test_history_limit_applies_after_owner_and_kind_filters(tmp_path):
    q = JobQueue(tmp_path)
    with q.connection(True) as c:
        c.executemany("""INSERT INTO jobs(id,owner,kind,resource,status,created,priority,metadata)
                         VALUES(?,?,'demo','cpu','completed',?,0,'{}')""",
                      [(str(n), 'user' if n < 105 else 'other', n) for n in range(109)])
    assert len(q.list_rows('user')) == 100
    assert len(q.list_rows('user', kind_prefix='de', limit=None)) == 105
    assert [r['id'] for r in q.list_rows('user', kind='demo', limit=2)] == ['104', '103']
    assert not q.list_rows('user', limit=0)
    with pytest.raises(ValueError):
        q.list_rows('user', limit=-1)


@pytest.mark.parametrize('legacy', [False, True])
def test_processes_share_first_boot_and_migration(tmp_path, legacy):
    if legacy:
        with sqlite3.connect(tmp_path / 'jobs.sqlite3') as c:
            c.execute("""CREATE TABLE jobs (
                id TEXT PRIMARY KEY, owner TEXT NOT NULL, kind TEXT NOT NULL, resource TEXT NOT NULL,
                status TEXT NOT NULL, created REAL NOT NULL, started REAL, finished REAL,
                priority INTEGER NOT NULL, pid INTEGER, token TEXT, cancel_requested INTEGER DEFAULT 0,
                message TEXT DEFAULT '', exit_code INTEGER, metadata TEXT NOT NULL)""")
            c.execute("""INSERT INTO jobs(id,owner,kind,resource,status,created,priority,metadata)
                         VALUES('old','user','demo','cpu','completed',1,0,'{}')""")
    code = """import sys
from backend.web_v2.job_queue import JobQueue
q = JobQueue(sys.argv[1])
job = q.enqueue('child', 'demo', 'cpu', {'command': ['unused']}, 'test')[0]
q.finish(job, 'completed')
"""

    def run(_):
        subprocess.run([sys.executable, '-B', '-c', code, str(tmp_path)], timeout=25, check=True)

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(run, range(4)))
    q = JobQueue(tmp_path)
    assert len(q.list_rows('child')) == 4
    if legacy:
        assert q.get('old')['status'] == 'completed'
