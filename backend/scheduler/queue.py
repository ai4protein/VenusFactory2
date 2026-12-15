"""Process-safe, persistent admission queue shared by the research application.

Fixed workers claim durable commands only when a resource slot is available.
Only metadata and non-secret command specifications are persisted. Credentials
remain in the worker environment. Lost executions require explicit resubmission.
"""
from __future__ import annotations
import asyncio
from contextvars import ContextVar

from contextlib import contextmanager, asynccontextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import signal
import sys
import time
import uuid

from .task_store import DONE as TERMINAL, DurableJobsMixin, LeaseLost

PROJECT = Path(__file__).resolve().parents[2]
_held_slot = ContextVar("venus_held_resource_slot", default=None)


def current_slot_id() -> str | None:
    """Return the slot held in this context, excluding inherited process slots."""
    return _held_slot.get()


def process_token(pid):
    try:
        stat = Path(f'/proc/{int(pid)}/stat').read_text().rsplit(')', 1)[1].split()
        if stat[0] == 'Z': return None
        return Path('/proc/sys/kernel/random/boot_id').read_text().strip() + ':' + stat[19]
    except (OSError, ValueError, IndexError): return None


class QueueCancelled(RuntimeError): pass


def check_execution_mode(kind, environment):
    """Apply current deployment policy even to previously queued commands."""
    if kind == 'scientist':
        from backend.compute.job_policy import check_scientist_mode

        check_scientist_mode(environment)


def stop_process_tree(pid, token):
    """Signal only processes whose recorded Linux start identities still match."""
    if not token or process_token(pid) != token: return
    descendants={int(pid):token}
    # Include descendants that made their own session/process group.
    parents={}
    for path in Path('/proc').iterdir():
        if not path.name.isdigit():continue
        try:
            stat=(path/'stat').read_text().rsplit(')',1)[1].split()
            parents[int(path.name)]=int(stat[1])
        except (OSError,ValueError,IndexError):pass
    for _ in range(32):
        found={p:process_token(p) for p,parent in parents.items() if parent in descendants and p not in descendants}
        if not found:break
        descendants.update({p:t for p,t in found.items() if t})
    for sig in [signal.SIGTERM,signal.SIGKILL]:
        for p,t in reversed(list(descendants.items())):
            if process_token(p)==t:
                try:os.kill(p,sig)
                except ProcessLookupError:pass
        if sig==signal.SIGTERM:time.sleep(.3)


class _QueueConnection(sqlite3.Connection):
    """Keep file cleanup local to the transaction that retired the task."""

    def retire(self, row):
        if row["kind"].startswith("mcp:") and row["dispatch"]:
            self.retired_inputs.append(row["dispatch"])


class JobQueue(DurableJobsMixin):
    SCHEMA_VERSION = 1

    def __init__(self, root=None):
        default = Path.home()/'.local/share/venusfactory/job-queue'/hashlib.sha256(str(PROJECT).encode()).hexdigest()[:16]
        self.root = Path(root or os.getenv('VENUS_JOB_QUEUE_ROOT') or default).resolve()
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.db = self.root/'jobs.sqlite3'
        # Readers and idle workers instantiate this facade on each request.
        # Avoid a writer lock once the current schema is committed.
        with self.connection() as c:
            if c.execute('PRAGMA user_version').fetchone()[0] >= self.SCHEMA_VERSION:
                return
        self._migrate()

    def _migrate(self):
        # SQLite cannot switch journal mode inside BEGIN IMMEDIATE. Serialize
        # first boot across API processes, then check the version again.
        with (self.root / '.schema.lock').open('a') as lock, self.connection() as c:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if c.execute('PRAGMA user_version').fetchone()[0] >= self.SCHEMA_VERSION:
                return
            c.execute('PRAGMA journal_mode=WAL')
            c.execute('BEGIN IMMEDIATE')
            c.execute('''CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY, owner TEXT NOT NULL, kind TEXT NOT NULL, resource TEXT NOT NULL,
                status TEXT NOT NULL, created REAL NOT NULL, started REAL, finished REAL,
                priority INTEGER NOT NULL, pid INTEGER, token TEXT, cancel_requested INTEGER DEFAULT 0,
                message TEXT DEFAULT '', exit_code INTEGER, metadata TEXT NOT NULL)''')
            c.execute('CREATE INDEX IF NOT EXISTS scheduling ON jobs(resource,status,created)')
            self.initialize_tasks(c)
            c.execute('''CREATE INDEX IF NOT EXISTS jobs_active_owner ON jobs(owner)
                         WHERE status IN ('queued','running')''')
            self.db.chmod(0o600)
            c.execute(f'PRAGMA user_version={self.SCHEMA_VERSION}')
            c.commit()

    @contextmanager
    def connection(self, write=False):
        c = sqlite3.connect(self.db, timeout=15, isolation_level=None, factory=_QueueConnection)
        c.retired_inputs = []
        c.row_factory = sqlite3.Row
        try:
            c.execute('PRAGMA busy_timeout=15000')
            if write: c.execute('BEGIN IMMEDIATE')
            yield c
            if write: c.commit()
        except BaseException:
            if write: c.rollback()
            raise
        finally: c.close()
        if write and c.retired_inputs:
            from backend.compute.job_policy import discard_tool_input
            for dispatch in c.retired_inputs:
                discard_tool_input(self.root, dispatch)

    @staticmethod
    def capacity(resource):
        family = resource.split(':')[0].upper()
        default = {'CPU': 2, 'GPU': 1, 'RESEARCH': 2, 'API': 2}[family]
        return max(1, int(os.getenv('VENUS_QUEUE_' + family + '_SLOTS', str(default))))

    def _recover(self, c):
        for r in c.execute("SELECT * FROM jobs WHERE status IN ('queued','running')").fetchall():
            managed = bool(r['dispatch'])
            if managed and r['status']=='queued':
                parent=json.loads(r['metadata']).get('parent_job')
                if self._parent_stopped(c, parent):
                    c.execute("UPDATE jobs SET status='cancelled',finished=?,cancel_requested=1,message='Parent stopped' WHERE id=?",(time.time(),r['id']))
                    self._event(c,r['id'],'run',{'run_id':r['id'],'status':'cancelled'})
                    c.retire(r)
                continue
            missing=(r['pid'] and process_token(r['pid']) != r['token']) or (not managed and not r['pid'] and time.time()-r['created'] > 120)
            expired=managed and r['lease_until'] and r['lease_until'] <= time.time()
            if missing or expired:
                child=json.loads(r['metadata']).get('_child')
                if child:stop_process_tree(child['pid'],child['token'])
                if expired:stop_process_tree(r['pid'],r['token'])
                status='cancelled' if r['cancel_requested'] else 'interrupted'
                message='Cancelled' if status=='cancelled' else 'Worker stopped; saved progress is available for review and resume'
                c.execute("UPDATE jobs SET status=?,finished=?,message=?,lease=NULL,lease_until=NULL WHERE id=?",(status,time.time(),message,r['id']))
                self._event(c,r['id'],'run',{'run_id':r['id'],'status':status,'message':message})
                c.retire(r)

    def child(self, identity, pid):
        with self.connection(True) as c:
            r=c.execute('SELECT metadata FROM jobs WHERE id=?',(identity,)).fetchone()
            metadata=json.loads(r['metadata']);metadata['_child']={'pid':pid,'token':process_token(pid)}
            c.execute('UPDATE jobs SET metadata=? WHERE id=?',(json.dumps(metadata),identity))

    def submit(self, owner, kind, resource='cpu', *, priority=0, metadata=None):
        from backend.compute.access import assert_resource_admitted
        assert_resource_admitted(resource)
        if not re.fullmatch(r'(cpu|gpu|research|api:[a-z0-9._-]+)', resource): raise ValueError('Invalid queue resource')
        identity = uuid.uuid4().hex
        with self.connection(True) as c:
            self._recover(c)
            count = c.execute("SELECT COUNT(*) FROM jobs WHERE status IN ('queued','running')").fetchone()[0]
            if count >= max(1, int(os.getenv('VENUS_QUEUE_MAX_PENDING', '256'))): raise ValueError('Job queue is full. Try again later.')
            mine = c.execute("SELECT COUNT(*) FROM jobs WHERE owner=? AND status IN ('queued','running')", (owner,)).fetchone()[0]
            if mine >= max(1, int(os.getenv('VENUS_QUEUE_MAX_PENDING_PER_OWNER','32'))): raise ValueError('Your job queue is full. Wait for a task to finish.')
            c.execute('INSERT INTO jobs(id,owner,kind,resource,status,created,priority,metadata) VALUES(?,?,?,?,?,?,?,?)', (identity, owner, kind, resource, 'queued', time.time(), max(0,min(20,priority)), json.dumps(metadata or {})))
        return identity

    def bind(self, identity, pid=None):
        pid = pid or os.getpid(); token = process_token(pid)
        if not token: raise ValueError('Worker identity unavailable')
        with self.connection(True) as c:
            r = c.execute('SELECT * FROM jobs WHERE id=?',(identity,)).fetchone()
            if not r: raise FileNotFoundError(identity)
            if r['pid'] and (r['pid'] != pid or r['token'] != token): raise ValueError('Job already has a worker')
            if r['status'] not in TERMINAL: c.execute('UPDATE jobs SET pid=?,token=? WHERE id=?',(pid,token,identity))

    def _eligible(self, c, resource):
        from backend.compute.access import assert_resource_admitted
        assert_resource_admitted(resource)
        active = c.execute("SELECT owner FROM jobs WHERE resource=? AND status='running'",(resource,)).fetchall()
        if len(active) >= self.capacity(resource): return None
        per_owner = max(1,int(os.getenv('VENUS_QUEUE_RUNNING_PER_OWNER','2')))
        # Priority aging: short predictions go first, older batch work catches up.
        waiting = c.execute("SELECT * FROM jobs WHERE resource=? AND status='queued' AND cancel_requested=0 ORDER BY (priority + (? - created)/60.0) DESC,created,id",(resource,time.time())).fetchall()
        return next((r['id'] for r in waiting if sum(x['owner']==r['owner'] for x in active)<per_owner), None)

    def claim(self, identity):
        with self.connection(True) as c:
            self._recover(c)
            r = c.execute('SELECT * FROM jobs WHERE id=?',(identity,)).fetchone()
            if not r: raise FileNotFoundError(identity)
            if r['cancel_requested'] or r['status'] in TERMINAL: raise QueueCancelled(r['status'])
            from backend.compute.access import assert_resource_admitted
            assert_resource_admitted(r['resource'])
            if r['pid'] != os.getpid() or r['token'] != process_token(os.getpid()): raise ValueError('Only the bound worker may acquire a slot')
            if r['status']=='running': return True
            if self._eligible(c,r['resource']) != identity: return False
            c.execute("UPDATE jobs SET status='running',started=?,message='Running' WHERE id=?",(time.time(),identity))
            return True

    @staticmethod
    def _positioned_rows(c, rows):
        positions = {}
        wanted = {}
        for r in rows:
            if r['status'] == 'queued':
                wanted.setdefault(r['resource'], set()).add(r['id'])
        now = time.time()
        for resource, ids in wanted.items():
            waiting = c.execute("""
                SELECT id FROM jobs WHERE resource=? AND status='queued'
                ORDER BY (priority + (? - created)/60.0) DESC,created,id
            """, (resource, now))
            for rank, row in enumerate(waiting, 1):
                if row['id'] in ids:
                    positions[row['id']] = rank
                    ids.remove(row['id'])
                    if not ids:
                        break
        results = []
        for row in rows:
            item = dict(row)
            item['metadata'] = json.loads(item['metadata'])
            item['position'] = positions.get(item['id'], 0)
            if item['position']:
                item['message'] = 'Waiting for ' + item['resource'].split(':')[0].upper()
            results.append(item)
        return results

    def get(self, identity, owner=None):
        with self.connection() as c:
            row = c.execute('SELECT * FROM jobs WHERE id=?', (identity,)).fetchone()
            if not row or (owner is not None and row['owner'] != owner):
                raise FileNotFoundError(identity)
            if row['status'] in TERMINAL:
                return self._positioned_rows(c, [row])[0]
        with self.connection(True) as c:
            self._recover(c)
            row = c.execute('SELECT * FROM jobs WHERE id=?', (identity,)).fetchone()
            if not row or (owner is not None and row['owner'] != owner):
                raise FileNotFoundError(identity)
            return self._positioned_rows(c, [row])[0]

    @staticmethod
    def public_row(row):
        fields = ('id', 'kind', 'resource', 'status', 'created', 'started', 'finished',
                  'position', 'message', 'exit_code', 'heartbeat', 'attempt')
        return {**{key: row[key] for key in fields}, 'cancel_requested': bool(row['cancel_requested'])}

    def public(self, identity, owner=None):
        return self.public_row(self.get(identity, owner))

    def list_rows(self, owner, kind=None, *, kind_prefix=None, limit=100):
        """Read one owner-scoped scheduler snapshot, including internal metadata."""
        query = """
            SELECT * FROM jobs WHERE owner=? AND (? IS NULL OR kind=?)
                AND (? IS NULL OR substr(kind,1,length(?))=?)
            ORDER BY created DESC LIMIT ?
        """
        if limit is not None and (type(limit) is not int or limit < 0):
            raise ValueError('Expected a nonnegative row limit or None')
        args = (owner, kind, kind, kind_prefix, kind_prefix, kind_prefix, -1 if limit is None else limit)
        with self.connection() as c:
            rows = c.execute(query, args).fetchall()
            if all(r['status'] in TERMINAL for r in rows):
                return self._positioned_rows(c, rows)
        # Active jobs may have lost their leases. Re-read the page after
        # recovery so its status, message and queue position agree.
        with self.connection(True) as c:
            self._recover(c)
            return self._positioned_rows(c, c.execute(query, args).fetchall())

    def list(self, owner, kind=None):
        return [self.public_row(row) for row in self.list_rows(owner, kind)]

    def cancel(self, identity, owner=None):
        with self.connection(True) as c:
            r=c.execute('SELECT * FROM jobs WHERE id=?',(identity,)).fetchone()
            if not r or (owner is not None and r['owner']!=owner): raise FileNotFoundError(identity)
            if r['status'] not in TERMINAL:
                if r['status'] == 'queued':
                    c.execute("UPDATE jobs SET status='cancelled',finished=?,cancel_requested=1,message='Cancelled' WHERE id=?", (time.time(), identity))
                    self._event(c, identity, 'run', {'run_id': identity, 'status': 'cancelled', 'message': 'Cancelled'})
                    c.retire(r)
                else: c.execute("UPDATE jobs SET cancel_requested=1,message='Stopping' WHERE id=?",(identity,))
        return self.public(identity,owner)

    def finish(self, identity, status, message='', exit_code=None, *, lease=None):
        if status not in TERMINAL: raise ValueError('Invalid terminal state')
        with self.connection(True) as c:
            row=c.execute('SELECT * FROM jobs WHERE id=?',(identity,)).fetchone()
            if not row:raise FileNotFoundError(identity)
            if lease is not None:
                self._check_lease(row, lease)
            if row['status'] not in {'queued','running'}:return
            if row['dispatch'] and row['status']=='running' and not lease:raise LeaseLost('A running task requires its current lease')
            if status != 'cancelled' and (row['cancel_requested'] or
                    self._parent_stopped(c, json.loads(row['metadata']).get('parent_job'))):
                # Cancellation committed before the worker's final write wins.
                status, message = 'cancelled', 'Cancelled'
            c.execute("UPDATE jobs SET status=?,finished=?,message=?,exit_code=?,lease=NULL,lease_until=NULL WHERE id=?",(status,time.time(),message or status.capitalize(),exit_code,identity))
            self._event(c,identity,'run',{'run_id':identity,'status':status,'message':message or status.capitalize()})
            c.retire(row)

    def files(self, identity, *, create=True):
        if not re.fullmatch('[a-f0-9]{32}',identity): raise ValueError('Invalid job ID')
        p = self.root / 'work' / identity
        if create:
            p.mkdir(parents=True, exist_ok=True, mode=0o700)
        return p


def launch(command, *, owner, kind, resource='cpu', env=None, cwd=PROJECT, stdout=None, pass_fds=(), timeout=3600, priority=0, metadata=None, queue=None,
           session_key=None, request_key=None, request_hash=None):
    from .worker_pool import submit_command
    return submit_command(command, owner=owner, kind=kind, resource=resource, env=env, cwd=cwd,
                          stdout=stdout, pass_fds=pass_fds, timeout=timeout, priority=priority,
                          metadata=metadata, queue=queue, session_key=session_key,
                          request_key=request_key, request_hash=request_hash)


@asynccontextmanager
async def resource_slot(resource, *, owner=None, kind='compute', on_wait=None):
    from backend.compute.access import assert_resource_admitted
    assert_resource_admitted(resource)
    q=JobQueue()
    inherited=_held_slot.get() or os.getenv('VENUS_QUEUE_JOB_ID')
    if inherited:
        try:
            held = q.get(inherited)
        except FileNotFoundError:
            held = None
        if held and held['status'] == 'running':
            if held['cancel_requested']:
                raise QueueCancelled('Parent job is stopping')
            if held['resource'] == resource:
                # Keep application failures outside the lookup exception handler.
                # A second acquisition can wait forever behind our own slot.
                yield held['id']
                return
    identity=q.submit(owner or os.getenv('VENUS_QUEUE_OWNER') or f'process:{os.getpid()}',kind,resource)
    q.bind(identity)
    try:
        while not q.claim(identity):
            if on_wait:on_wait(q.public(identity))
            await asyncio.sleep(.2)
        token = _held_slot.set(identity)
        try:
            yield identity
        finally:
            _held_slot.reset(token)
    except asyncio.CancelledError:
        q.cancel(identity);q.finish(identity,'cancelled');raise
    except BaseException:
        q.finish(identity,'failed');raise
    else:q.finish(identity,'completed')


def run_in_slot(resource, callback, *args, **kwargs):
    """For synchronous worker code; nested async adapters share the claimed slot."""
    async def run():
        async with resource_slot(resource):
            return await asyncio.to_thread(callback, *args, **kwargs)
    return asyncio.run(run())
