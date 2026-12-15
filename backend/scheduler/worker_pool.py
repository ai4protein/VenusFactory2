"""Small detached supervisor with fixed workers; queued tasks own no process.

Command environments store references to credentials, never their values. The
supervisor inherits credentials at startup. A namespace isolates runtime modes
and configuration generations while all pools share the same resource limits.
"""
from __future__ import annotations
from contextlib import contextmanager
import fcntl
import hashlib
import json
import math
import logging
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from backend.compute import job_policy
from .commands import WORKER_MODULE
from .queue import JobQueue, PROJECT, TERMINAL, QueueCancelled, check_execution_mode, process_token, stop_process_tree
from .task_store import LeaseLost
from backend.runtime_identity import loaded_source_revision

ENV_PREFIXES=('VENUS','WEBUI','PYTHON','CUDA','OMP_','OPENBLAS_','MKL_','CONDA','HF_','HUGGINGFACE','LD_','LC_')
SECRET_WORDS=('KEY','SECRET','TOKEN','PASSWORD','CREDENTIAL','AUTH')


def command_environment(env):
    public={};references=[]
    for key,value in env.items():
        if any(word in key.upper() for word in SECRET_WORDS):references.append(key)
        else:public[key]=str(value)
    return public,sorted(references)


def namespace_for(env):
    # Only the digest is persisted. Changing credentials makes a fresh pool.
    public,refs=command_environment(env)
    stable={k:v for k,v in public.items() if k not in {'VENUS_QUEUE_JOB_ID','VENUS_QUEUE_OWNER','VENUS_QUEUE_LEASE_TOKEN','TEMP_OUTPUTS_DIR','SHLVL','_'}}
    if 'PYTHONPATH' in stable:stable['PYTHONPATH']=os.pathsep.join(dict.fromkeys(stable['PYTHONPATH'].split(os.pathsep)))
    stable.update({k:env[k] for k in refs})
    # The same checkout and environment can contain a new revision after restart.
    stable["__venus_source_revision__"] = loaded_source_revision()
    return hashlib.sha256(json.dumps(stable,sort_keys=True).encode()).hexdigest()[:24]


class QueuedProcess:
    def __init__(self, queue, identity):self.queue,self.identity=queue,identity
    @property
    def pid(self):return self.queue.get(self.identity).get('pid') or 0
    def poll(self):
        row=self.queue.get(self.identity)
        if row['status'] not in TERMINAL:
            return None
        if row['status'] in {'cancelled', 'failed', 'interrupted'}:
            return row['exit_code'] or 1
        if row['exit_code'] is not None:
            return row['exit_code']
        return 0 if row['status'] == 'completed' else 1
    def wait(self, timeout=None):
        until=time.monotonic()+timeout if timeout is not None else float('inf')
        while (code:=self.poll()) is None:
            if time.monotonic()>until:raise subprocess.TimeoutExpired('queued task',timeout)
            time.sleep(.05)
        return code
    def kill(self):
        row=self.queue.get(self.identity)
        if row['status']=='running' and process_token(row['pid'])==row['token']:os.kill(row['pid'],signal.SIGKILL)
        elif row['status']=='queued':self.queue.cancel(self.identity)
    def terminate(self):self.queue.cancel(self.identity)


@contextmanager
def pool_guard(q, namespace):
    folder=q.root/'pools'/namespace;folder.mkdir(parents=True,exist_ok=True,mode=0o700)
    with (folder/'start.lock').open('a') as guard:
        fcntl.flock(guard,fcntl.LOCK_EX)
        yield folder


def supervisor_alive(folder):
    try:
        record = json.loads((folder / "supervisor.json").read_text())
        pid, token = record["pid"], record["token"]
        return isinstance(pid, int) and pid > 1 and bool(token) and process_token(pid) == token
    except (OSError, ValueError, TypeError, KeyError):
        return False


def recovery_scope(environment, refs):
    """Bind restarts to the same code, installation, mode and credential set."""
    keys = {"WEBUI_V2_MODE", "VENUS_RUNTIME_ROOT", "VENUS_JOB_QUEUE_ROOT", "CUDA_VISIBLE_DEVICES"}
    keys.update(refs)
    return namespace_for({key: environment.get(key) for key in keys})


def _ensure_pool_locked(q, namespace, env, folder):
    record=folder/'supervisor.json'
    if supervisor_alive(folder):
        return
    boot=dict(env,VENUS_JOB_QUEUE_ROOT=str(q.root),PYTHONPATH=str(PROJECT)+os.pathsep+str(PROJECT/'src')+os.pathsep+env.get('PYTHONPATH',''))
    for key in ('VENUS_QUEUE_JOB_ID','VENUS_QUEUE_OWNER','VENUS_QUEUE_LEASE_TOKEN'):boot.pop(key,None)
    with (folder/'supervisor.log').open('ab') as log:
        proc=subprocess.Popen([sys.executable,'-B','-u','-m',WORKER_MODULE,'supervise',namespace],env=boot,cwd=PROJECT,
                              stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    token=process_token(proc.pid)
    if not token:raise RuntimeError('Worker supervisor did not start')
    temp=record.with_suffix('.tmp')
    temp.write_text(json.dumps({'pid':proc.pid,'token':token}))
    temp.chmod(0o600)
    os.replace(temp,record)


def ensure_pool(q, namespace, env):
    with pool_guard(q, namespace) as folder:
        _ensure_pool_locked(q, namespace, env, folder)


def submit_command(command, *, owner, kind, resource, env, cwd, stdout, pass_fds, timeout, priority, metadata, queue,
                   session_key, request_key, request_hash):
    q=queue or JobQueue();requested=dict(os.environ if env is None else env)
    # Preserve the application's import environment when started from a bootstrap
    # (e.g. locally installed wheels), not just its inherited PYTHONPATH.
    paths=[str(PROJECT),str(PROJECT/'src'),*requested.get('PYTHONPATH','').split(os.pathsep),*sys.path]
    requested['PYTHONPATH']=os.pathsep.join(dict.fromkeys(p for p in paths if p))
    baseline={**os.environ,**requested}
    for key in ('VENUS_QUEUE_JOB_ID','VENUS_QUEUE_OWNER','VENUS_QUEUE_LEASE_TOKEN'):baseline.pop(key,None)
    baseline['VENUS_JOB_QUEUE_ROOT']=str(q.root)
    baseline['PYTHONPATH']=str(PROJECT)+os.pathsep+str(PROJECT/'src')+os.pathsep+baseline.get('PYTHONPATH','')
    public,refs=command_environment(requested)
    for key in ('VENUS_QUEUE_JOB_ID','VENUS_QUEUE_OWNER','VENUS_QUEUE_LEASE_TOKEN'):public.pop(key,None)
    refs=[key for key in refs if key!='VENUS_QUEUE_LEASE_TOKEN']
    namespace=namespace_for(baseline)
    leases=[str(Path(os.readlink(f'/proc/self/fd/{fd}')).resolve()) for fd in pass_fds]
    log_path=str(Path(stdout.name).resolve()) if stdout is not None else None
    spec={'command':[str(x) for x in command],'cwd':str(cwd),'timeout':float(timeout),
          'environment':public,'credential_refs':refs,'leases':leases,'log':log_path,
          'recovery_scope':recovery_scope(baseline,refs)}
    from backend.compute.admission import enqueue
    # Admission and pool retirement share a lock: a newly queued task must not
    # arrive between the supervisor's empty-queue check and its shutdown.
    with pool_guard(q, namespace) as folder:
        identity,created=enqueue(q,owner,kind,resource,spec,namespace,metadata=metadata,priority=priority,
                                  session_key=session_key,request_key=request_key,request_hash=request_hash)
        if created:
            # The committed dispatch is authoritative. A legacy mirror failure
            # cannot turn an accepted command into a client-visible submission error.
            try:
                command_file = q.files(identity) / "command.json"
                temp = command_file.with_suffix(".tmp")
                with temp.open("x") as output:
                    os.fchmod(output.fileno(), 0o600)
                    json.dump({**spec, "pass_fds": []}, output)
                os.replace(temp, command_file)
            except OSError:
                logging.getLogger(__name__).warning("Could not cache the queue command mirror")
        try:
            if os.getenv('VENUS_WORKER_AUTOSTART','1')=='1':_ensure_pool_locked(q,namespace,baseline,folder)
        except BaseException:
            if created:q.finish(identity,'failed','Worker pool could not start')
            raise
    return identity,QueuedProcess(q,identity)


def execute(q, row, *, slot_fds=()):
    identity,lease,spec=row['id'],row['lease'],row['dispatch']
    env=dict(spec['environment'])
    env.update(VENUS_JOB_QUEUE_ROOT=str(q.root),VENUS_QUEUE_JOB_ID=identity,VENUS_QUEUE_LEASE_TOKEN=lease,VENUS_QUEUE_OWNER=row['owner'])
    env['PYTHONPATH']=str(PROJECT)+os.pathsep+str(PROJECT/'src')+os.pathsep+env.get('PYTHONPATH','')
    proc=None;child_token=None;locks=[];status='failed';message='Worker stopped';code=None
    parent=row['metadata'].get('parent_job')
    log_path=Path(spec['log']) if spec.get('log') else q.files(identity)/'worker.log'
    try:
        check_execution_mode(row['kind'], env)
        for key in spec['credential_refs']:
            if key not in os.environ:
                message='Worker credentials are not configured'
                return
            env[key]=os.environ[key]
        job_policy.authorize_tool(row["metadata"])
        for path in spec.get('leases',[]):
            lock=open(path,'a');locks.append(lock);until=time.monotonic()+15
            while True:
                try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);break
                except BlockingIOError:
                    if time.monotonic()>until:raise RuntimeError('Execution lease is still held')
                    if q.execution_cancelled(identity, lease, parent):
                        raise QueueCancelled('Cancelled')
                    q.heartbeat(identity,lease);time.sleep(.1)
        if q.execution_cancelled(identity, lease, parent):
            raise QueueCancelled('Cancelled')
        with log_path.open('ab') as log:
            proc=subprocess.Popen([sys.executable,'-B','-u','-m',WORKER_MODULE,'child',identity,lease],env=env,cwd=spec['cwd'],pass_fds=slot_fds,
                                  stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        child_token=process_token(proc.pid);started=time.monotonic();beat=0
        while proc.poll() is None:
            now=time.monotonic()
            if now-beat>=1:q.heartbeat(identity,lease);beat=now
            if q.execution_cancelled(identity, lease, parent):
                status,message='cancelled','Cancelled';break
            if now-started>spec['timeout']:
                status,message='failed','Execution time limit reached';break
            time.sleep(.1)
        else:
            code=proc.returncode
            if code == 0:
                status, message = job_policy.completion_status(row["metadata"])
            else:
                status, message = "failed", "Process exited unsuccessfully"
    except LeaseLost:
        return
    except QueueCancelled as exc:
        status,message='cancelled',str(exc)
    except Exception as exc:
        message='Task could not execute: '+type(exc).__name__
    finally:
        if proc:
            stop_process_tree(proc.pid,child_token)
            # Child may have exited first, leaving descendants in its group.
            try:os.killpg(proc.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            proc.wait()
        for lock in locks:lock.close()
        try:q.finish(identity,status,message,code,lease=lease)
        except LeaseLost:pass
        job_policy.release_quota(row["metadata"])


def child(identity, lease):
    q=JobQueue();q.attach_child(identity,lease,os.getpid())
    row=q.get(identity);spec=json.loads(row['dispatch'])
    check_execution_mode(row['kind'], spec['environment'])
    job_policy.authorize_tool(row["metadata"])
    job_policy.record_worker(row["metadata"])
    command = list(spec['command'])
    # Persisted jobs from before the package move retain their original record.
    if '-m' in command:
        index = command.index('-m') + 1
        if index < len(command):
            for old, new in [('web_v2', 'backend.web_v2'), ('tool_runtime', 'mcp_tools.scheduler'), ('mcp_tools.tool_runtime', 'mcp_tools.scheduler')]:
                if command[index] == old or command[index].startswith(old + '.'):
                    command[index] = new + command[index][len(old):]
                    break
    os.execvpe(command[0],command,os.environ.copy())


def work(namespace, family, supervisor_pid=None):
    from .worker_slots import worker_slot
    q=JobQueue()
    stopping=False
    def stop(*_):
        nonlocal stopping
        stopping=True
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
    # A killed supervisor cannot reap its workers. Finish the current lease,
    # then retire instead of leaving a second pool claiming new tasks forever.
    while not stopping and (supervisor_pid is None or os.getppid() == supervisor_pid):
        with worker_slot(q, namespace, family) as (can_claim, slot_fds):
            row = q.claim_next(namespace, family) if can_claim else None
            if row:
                execute(q, row, slot_fds=slot_fds)
        if not row or slot_fds:
            time.sleep(.2)


def stop_workers(workers):
    for proc in workers.values():
        if proc.poll() is None:proc.terminate()
    deadline=time.monotonic()+5
    for proc in workers.values():
        try:proc.wait(timeout=max(.01,deadline-time.monotonic()))
        except subprocess.TimeoutExpired:proc.kill();proc.wait()
    workers.clear()


def idle_timeout():
    if os.getenv('VENUS_WORKER_AUTOSTART','1')!='1':return 0.
    try:value=float(os.getenv('VENUS_WORKER_IDLE_TIMEOUT','60'))
    except ValueError:return 60.
    return max(1.,value) if math.isfinite(value) and value>0 else 60.


def retire_idle_pool(q, namespace, workers, supervisor_guard=None):
    with pool_guard(q, namespace) as folder:
        with q.connection() as c:
            pending=c.execute("SELECT COUNT(*) FROM jobs WHERE namespace=? AND status IN ('queued','running')",(namespace,)).fetchone()[0]
        if pending:return False
        stop_workers(workers)
        record=folder/'supervisor.json'
        try:
            if json.loads(record.read_text())['pid']==os.getpid():record.unlink()
        except (FileNotFoundError,ValueError,KeyError):pass
        if supervisor_guard is not None:
            fcntl.flock(supervisor_guard,fcntl.LOCK_UN)
        return True


def supervise(namespace):
    q=JobQueue();folder=q.root/'pools'/namespace
    with (folder/'supervisor.lock').open('a') as guard:
        try:fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return
        workers={};stopping=False;idle_since=time.monotonic()
        def stop(*_):
            nonlocal stopping
            stopping=True
        signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
        limits={'research':2,'cpu':2,'gpu':1,'api':4}
        try:
            while not stopping:
                for family,default in limits.items():
                    count=max(1,min(16,int(os.getenv('VENUS_WORKERS_'+family.upper(),str(default)))))
                    for slot in range(count):
                        key=(family,slot);old=workers.get(key)
                        if old is None or old.poll() is not None:
                            workers[key]=subprocess.Popen([sys.executable,'-B','-u','-m',WORKER_MODULE,'work',namespace,family,str(os.getpid())],stdin=subprocess.DEVNULL)
                with q.connection(True) as c:
                    q._recover(c)
                    pending=c.execute("SELECT COUNT(*) FROM jobs WHERE namespace=? AND status IN ('queued','running')",(namespace,)).fetchone()[0]
                if pending:idle_since=time.monotonic()
                elif (timeout:=idle_timeout()) and time.monotonic()-idle_since>=timeout and retire_idle_pool(q,namespace,workers,guard):break
                time.sleep(.5)
        finally:
            stop_workers(workers)
            with q.connection(True) as c:q._recover(c)


def main():
    if sys.argv[1]=='supervise':supervise(sys.argv[2])
    elif sys.argv[1]=='work':work(sys.argv[2],sys.argv[3],int(sys.argv[4]) if len(sys.argv)>4 else None)
    elif sys.argv[1]=='child':child(sys.argv[2],sys.argv[3])


if __name__ == "__main__":
    main()
