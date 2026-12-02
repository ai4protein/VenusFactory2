"""Mounted read-only; no application imports or credentials in the child."""
import os
import base64
import json
import resource
import runpy
import sys
import shlex
import shutil

kind, seconds, payload = sys.argv[1], int(sys.argv[2]), sys.argv[3]
resource.setrlimit(resource.RLIMIT_CPU,(seconds,seconds))
memory=int(os.environ['VENUS_SANDBOX_MEMORY_BYTES'])
# CUDA reserves large virtual address ranges. Only a host-verified PBS cgroup
# profile can use physical-memory accounting instead of the CPU address cap.
if os.environ.get('VENUS_SANDBOX_MEMORY_POLICY') != 'pbs':
    resource.setrlimit(resource.RLIMIT_AS,(memory,memory))
resource.setrlimit(resource.RLIMIT_FSIZE,(100*1024**2,100*1024**2))
resource.setrlimit(resource.RLIMIT_NOFILE,(128,128))
resource.setrlimit(resource.RLIMIT_NPROC,(16,16))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
os.umask(0o077)
os.chdir('/workspace')
# Bound CPU parallelism before denying changes to affinity in untrusted code.
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
# Load only the host-mounted policy; /workspace cannot shadow this import.
policy=runpy.run_path('/sandbox_seccomp.py')
policy['install']()
if kind=='python':
    arguments = json.loads(base64.urlsafe_b64decode(sys.argv[4])) if len(sys.argv) > 4 else []
    # Match Python's script imports while keeping the session root available.
    workspace = os.getcwd()
    script_dir = os.path.dirname(os.path.abspath(payload))
    import_roots = [script_dir] if script_dir == workspace else [script_dir, workspace]
    sys.path[:] = import_roots + [entry for entry in sys.path if entry not in import_roots]
    sys.argv = [payload, *arguments]
    runpy.run_path(payload,run_name='__main__')
elif kind=='shell':
    # A plain external command can replace the runner; /bin/sh would fork even
    # for `python analysis.py`. Shell syntax still stays under the syscall policy.
    lexer=shlex.shlex(payload,posix=True,punctuation_chars=True);lexer.whitespace_split=True
    tokens=list(lexer)
    if tokens and not any(t in {';','|','||','&','&&','<','>','>>','(',')'} for t in tokens) and not any(c in payload for c in '$`*?\n'):
        args=shlex.split(payload)
        if shutil.which(args[0]):os.execvp(args[0],args)
    os.execv('/bin/sh',['sh','-c',payload])
else:raise SystemExit('Unsupported execution')
