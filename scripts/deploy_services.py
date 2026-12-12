#!/usr/bin/env python3
"""Supervise local/online API and MCP services inside one PBS allocation."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import signal
import shutil
import socket
import subprocess
import sys
import time
from urllib.error import HTTPError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]


def arguments(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["local", "online", "both"], default="both")
    parser.add_argument("--online-port", type=int, default=7863)
    parser.add_argument("--local-port", type=int, default=7862)
    parser.add_argument("--online-mcp-port", type=int, default=8085)
    parser.add_argument("--local-mcp-port", type=int, default=8084)
    parser.add_argument("--local-kimi-port", type=int, default=58628)
    parser.add_argument("--runtime-root", type=Path, default=ROOT / "runtime")
    parser.add_argument("--frontend-dist", type=Path, default=ROOT / "frontend/dist")
    parser.add_argument("--env-file", type=Path, default=ROOT / ".env")
    parser.add_argument("--frp-executable", type=Path)
    parser.add_argument("--frp-config", type=Path)
    parser.add_argument("--startup-timeout", type=int, default=120)
    args = parser.parse_args(argv)
    if bool(args.frp_executable) != bool(args.frp_config):
        parser.error("Specify both FRP executable and private configuration, or neither")
    return args


def service_plan(args, inherited=None):
    from backend.web_v2.runtime_paths import AREAS
    base = dict(os.environ if inherited is None else inherited)
    modes = ["online", "local"] if args.mode == "both" else [args.mode]
    ports = [getattr(args, mode + suffix) for mode in modes for suffix in ("_port", "_mcp_port")]
    if "local" in modes:
        ports.append(args.local_kimi_port)
    if len(set(ports)) != len(ports) or any(not 1 <= port <= 65535 for port in ports):
        raise ValueError("API and MCP services require distinct valid ports")
    plans = []
    for mode in modes:
        runtime = args.runtime_root.resolve() / mode
        env = dict(base, WEBUI_V2_MODE=mode, VENUS_RUNTIME_ROOT=str(args.runtime_root.resolve()),
                   PYTHONUNBUFFERED="1", PYTHONDONTWRITEBYTECODE="1")
        env.update({name: str(runtime / area) for name, area in AREAS.items()})
        if args.mode == "both" and env.get("VENUS_QUEUE_GPU_SLOTS", "1") == "1":
            env["VENUS_SHARED_GPU_GATE"] = str(args.runtime_root.resolve() / "services" / "gpu.lock")
        env["KIMI_CODE_HOME"] = str(runtime / "control/kimi")
        if mode == "local":
            env.update(KIMI_PORT=str(args.local_kimi_port), KIMI_EXTERNAL="0",
                       KIMI_BASE_URL=f"http://127.0.0.1:{args.local_kimi_port}")
        env.setdefault("OMP_NUM_THREADS", "2")
        env.setdefault("OPENBLAS_NUM_THREADS", "2")
        command = [sys.executable, "-u", str(ROOT / "scripts/serve.py"), "--mode", mode,
                   "--port", str(getattr(args, mode + "_port")),
                   "--mcp-port", str(getattr(args, mode + "_mcp_port")),
                   "--runtime-root", str(args.runtime_root.resolve()),
                   "--frontend-dist", str(args.frontend_dist.resolve()), "--env-file", str(args.env_file.resolve())]
        plans.append({"mode": mode, "command": command, "env": env, "port": getattr(args, mode + "_port"),
                      "mcp_port": getattr(args, mode + "_mcp_port"), "runtime": runtime})
    return plans


def prepare_harness_home(plan, source=None):
    """Seed settings once; each mode owns its MCP configuration and daemon state."""
    source = Path(source or os.environ.get("KIMI_CONFIG_DIR") or Path.home() / ".kimi-code")
    destination = Path(plan["env"]["KIMI_CODE_HOME"])
    destination.mkdir(parents=True, exist_ok=True, mode=0o700)
    for name in ("config.toml", "providers", "credentials.json", "auth.json"):
        src, dst = source / name, destination / name
        if not src.exists() or dst.exists():
            continue
        if src.is_dir():
            shutil.copytree(src, dst)
            for item in dst.rglob("*"):
                item.chmod(0o700 if item.is_dir() else 0o600)
            dst.chmod(0o700)
        else:
            shutil.copy2(src, dst)
            dst.chmod(0o600)


def deployment_identity(frontend_dist, root=ROOT):
    """Record the loaded revision privately, without reading environment values."""
    root = Path(root).resolve()
    result = {"source_root": str(root), "source_revision": None, "source_dirty": None,
              "frontend_index_sha256": hashlib.sha256((Path(frontend_dist) / "index.html").read_bytes()).hexdigest()}
    try:
        def git(*arguments):
            return subprocess.run(["git", "-C", str(root), *arguments], check=True,
                                  capture_output=True, text=True, timeout=10).stdout.strip()

        if Path(git("rev-parse", "--show-toplevel")).resolve() == root:
            result["source_revision"] = git("rev-parse", "HEAD")
            result["source_dirty"] = bool(git("status", "--porcelain", "--untracked-files=normal"))
    except (OSError, subprocess.SubprocessError):
        pass  # Source archives can run without Git metadata.
    return result


API_READINESS_CONTRACTS = (
    ("/api/chat/agent-execution-options", {"harnesses": list, "models": list, "combinations": list}),
    ("/api/chat/science-goals/catalog?view=composer", {"drivers": list, "execution": dict}),
    ("/api/report/options", {"models": list, "analyses": list, "chapters": list}),
    ("/api/model-platform/catalog?limit=1", {"items": list, "categories": dict, "total": int}),
    ("/api/rsi-plaza/cases?limit=1", {"items": list, "total": int}),
)
_MAX_READINESS_BYTES = 1024 * 1024


def readiness_failure(port, kind, *, lightweight=False):
    """Probe workspace contracts without executing models or returning response bodies."""
    if kind not in {"api", "mcp"}:
        raise ValueError("Unknown service kind")
    path = "/ready" if lightweight and kind == "api" else "/health"

    def read():
        with urlopen(f"http://127.0.0.1:{port}{path}", timeout=2) as response:
            raw = response.read(_MAX_READINESS_BYTES + 1)
        if len(raw) > _MAX_READINESS_BYTES:
            raise ValueError("Oversized readiness response")
        return json.loads(raw)

    try:
        health = read()
        if path == "/ready":
            if isinstance(health, dict) and health.get("ready") is True:
                return None
            return {"path": path, "reason": "runtime unavailable"}
        ready = isinstance(health, dict) and (
            health.get("status") == "ready" if kind == "mcp" else health.get("success") is True
        )
        if not ready:
            return {"path": path, "reason": "service is not healthy"}
        if kind == "api":
            path = "/ready"
            runtime = read()
            if not isinstance(runtime, dict) or runtime.get("ready") is not True:
                return {"path": path, "reason": "runtime unavailable"}
            for path, fields in API_READINESS_CONTRACTS:
                value = read()
                if not isinstance(value, dict) or any(type(value.get(key)) is not expected for key, expected in fields.items()):
                    return {"path": path, "reason": "invalid response contract"}
    except HTTPError as exc:
        return {"path": path, "reason": f"HTTP {exc.code}"}
    except OSError:
        return {"path": path, "reason": "connection failed or timed out"}
    except ValueError:
        return {"path": path, "reason": "invalid JSON response"}
    return None


def service_ready(port, kind):
    return readiness_failure(port, kind) is None


def remember_children(processes, owned):
    import psutil
    for process in processes:
        if process.poll() is not None:
            continue
        try:
            parent = psutil.Process(process.pid)
            for child in [parent, *parent.children(recursive=True)]:
                owned[child.pid] = child
        except psutil.NoSuchProcess:
            pass


def stop_children(processes, owned=None):
    """Stop recorded descendants too if their parent API has already exited."""
    import psutil
    owned = {} if owned is None else owned
    remember_children(processes, owned)
    for child in owned.values():
        try:
            child.terminate()
        except psutil.NoSuchProcess:
            pass
    _, alive = psutil.wait_procs(list(owned.values()), timeout=20)
    for child in alive:
        try:
            child.kill()
        except psutil.NoSuchProcess:
            pass
    psutil.wait_procs(alive, timeout=5)


class ServiceRetries:
    """Retry each failed service independently, without restarting its peers."""

    def __init__(self):
        self.failures = 0
        self.retry_at = None
        self.stable_since = None
        self.restarts = 0

    def tick(self, process, now, spawn):
        if process.poll() is None:
            if self.stable_since is None:
                self.stable_since = now
            if now - self.stable_since >= 60:
                self.failures = 0
            return process
        self.stable_since = None
        if self.retry_at is None:
            self.retry_at = now + min(60, 2 ** min(self.failures, 6))
            self.failures += 1
        if now < self.retry_at:
            return process

        self.retry_at = None
        try:
            replacement = spawn()
        except OSError as exc:
            print("Service launch failed:", type(exc).__name__, flush=True)
            return process
        self.restarts += 1
        return replacement


def launch_child(command, cwd, log, env=None):
    return subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                            stdout=log, stderr=subprocess.STDOUT, start_new_session=True)


def monitor_services(children, starters, owned, state, stopping, save):
    """Monitor lightweight readiness. A slow check must never kill a running job."""
    retries = [ServiceRetries() for _ in children]
    next_check = 0
    services = state["services"]
    while not stopping():
        remember_children(children, owned)
        now = time.monotonic()
        changed = False
        for index, worker in enumerate(children):
            if stopping():
                return
            replacement = retries[index].tick(worker, now, starters[index])
            if replacement is not worker:
                children[index] = replacement
                if index < len(services):
                    services[index].update(pid=replacement.pid, restarts=retries[index].restarts)
                else:
                    state["frp_restarts"] = retries[index].restarts
                changed = True
        if changed or now >= next_check:
            failures = []
            for index, process in enumerate(children):
                api = index < len(services)
                name = services[index]["mode"] if api else "frp"
                if process.poll() is not None:
                    failures.append({"service": name, "reason": "waiting for restart"})
                elif api:
                    failure = readiness_failure(services[index]["port"], "api", lightweight=True)
                    if failure:
                        failures.append({"service": name, **failure})
            status = "degraded" if failures else "ready"
            if changed or state["status"] != status or state["pending_checks"] != failures:
                state.update(status=status, pending_checks=failures)
                save()
            next_check = now + (5 if failures else 15)
        time.sleep(1)


def main(argv=None):
    import fcntl
    args = arguments(argv)
    os.umask(0o077)
    plans = service_plan(args)
    if not (args.frontend_dist / "index.html").is_file():
        raise SystemExit("Build frontend/ before submitting this job")
    control = args.runtime_root.resolve() / "services"
    control.mkdir(parents=True, exist_ok=True)
    lock = (control / "deployment.lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    for plan in plans:
        ports = [plan["port"], plan["mcp_port"]]
        if plan["mode"] == "local":
            ports.append(args.local_kimi_port)
        for port in ports:
            with socket.socket() as probe:
                probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                probe.bind(("127.0.0.1", port))
    children, streams, owned, starters = [], [], {}, []
    from functools import partial
    stopping = False

    def request_stop(*_):
        nonlocal stopping
        stopping = True

    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sig, request_stop)
    state = {"job_id": os.getenv("PBS_JOBID"), "host": socket.gethostname(), "status": "starting", "services": [],
             "started_at": datetime.now(timezone.utc).isoformat(),
             **deployment_identity(args.frontend_dist)}

    def save():
        pending = control / "deployment.json.tmp"
        pending.write_text(json.dumps(state, indent=2) + "\n")
        pending.replace(control / "deployment.json")

    try:
        for plan in plans:
            prepare_harness_home(plan)
            logs = plan["runtime"] / "logs"
            logs.mkdir(parents=True, exist_ok=True)
            log = (logs / "web.log").open("ab"); streams.append(log)
            starters.append(partial(launch_child, plan["command"], ROOT, log, plan["env"]))
            child = starters[-1]()
            children.append(child)
            state["services"].append({"mode": plan["mode"], "pid": child.pid, "port": plan["port"],
                                      "mcp_port": plan["mcp_port"], "log": str(logs / "web.log")})
        save()
        deadline = time.monotonic() + args.startup_timeout
        # Check the public pair first. A cold operator library belongs to local
        # and must not delay the public tunnel after online passed every check.
        checks = {
            plan["mode"]: [(plan["port"], "api"), (plan["mcp_port"], "mcp")]
            for plan in plans
        }
        pending = {check for pair in checks.values() for check in pair}
        tunnel_mode = "online" if "online" in checks else "local"
        while pending and not stopping:
            remember_children(children, owned)
            if any(child.poll() is not None for child in children):
                raise RuntimeError("A service exited during startup; inspect its log")
            failures = []
            for mode, checks_for_mode in checks.items():
                for port, kind in checks_for_mode:
                    if (port, kind) not in pending:
                        continue
                    failure = readiness_failure(port, kind)
                    if failure is None:
                        pending.remove((port, kind))
                    else:
                        failures.append({"port": port, "kind": kind, **failure})
                if (mode == tunnel_mode and args.frp_executable and not stopping
                        and len(children) == len(plans) and pending.isdisjoint(checks_for_mode)):
                    if any(child.poll() is not None for child in children):
                        raise RuntimeError("A service exited before forwarding; inspect its log")
                    log = (control / "frp.log").open("ab")
                    streams.append(log)
                    executable = args.frp_executable.resolve()
                    command = [str(executable), "-c", str(args.frp_config.resolve())]
                    starters.append(partial(launch_child, command, executable.parent, log))
                    children.append(starters[-1]())
            if state.get("pending_checks") != failures:
                state["pending_checks"] = failures
                save()
            if pending and time.monotonic() >= deadline:
                detail = "; ".join(f"{item['kind']}:{item['port']} {item['path']} ({item['reason']})" for item in failures)
                raise RuntimeError("Services did not become ready before the startup deadline: " + detail)
            time.sleep(.5)
        if not stopping:
            state["status"] = "ready"; save()
            print(json.dumps(state), flush=True)
        monitor_services(children, starters, owned, state, lambda: stopping, save)
    except BaseException:
        state["status"] = "failed"
        raise
    finally:
        stop_children(children, owned)
        if state["status"] != "failed":
            state["status"] = "stopped"
        save()
        for stream in streams:
            stream.close()
        lock.close()


if __name__ == "__main__":
    main()
