import importlib.util
from pathlib import Path
import pytest

spec = importlib.util.spec_from_file_location("deployment_services", Path(__file__).resolve().parents[2] / "scripts/deploy_services.py")
deployment = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deployment)


def test_both_modes_override_inherited_paths_and_use_distinct_ports(tmp_path):
    args = deployment.arguments(["--runtime-root", str(tmp_path)])
    plans = deployment.service_plan(args, {"VENUS_JOB_QUEUE_ROOT": "/old/shared", "VENUS_USAGE_DB": "/old/shared.db"})
    assert [p["mode"] for p in plans] == ["online", "local"]
    assert len({p[k] for p in plans for k in ["port", "mcp_port"]}) == 4
    for plan in plans:
        assert Path(plan["env"]["VENUS_JOB_QUEUE_ROOT"]) == tmp_path / plan["mode"] / "queue"
        assert Path(plan["env"]["VENUS_USAGE_DB"]).is_relative_to(tmp_path / plan["mode"])
        assert "--mode" in plan["command"] and plan["mode"] in plan["command"]
        assert Path(plan["env"]["KIMI_CODE_HOME"]) == tmp_path / plan["mode"] / "control/kimi"


def test_harness_settings_are_private_and_do_not_copy_global_sessions_or_mcp(tmp_path):
    source = tmp_path / "personal"
    source.mkdir()
    for name in ["config.toml", "mcp.json", "sessions.json"]:
        (source / name).write_text("fixture")
    plans = deployment.service_plan(deployment.arguments(["--runtime-root", str(tmp_path / "runtime")]), {})
    for plan in plans:
        deployment.prepare_harness_home(plan, source)
        home = Path(plan["env"]["KIMI_CODE_HOME"])
        assert (home / "config.toml").read_text() == "fixture"
        assert not (home / "mcp.json").exists()
        assert not (home / "sessions.json").exists()
        (home / "config.toml").write_text("mode-specific")
        deployment.prepare_harness_home(plan, source)
        assert (home / "config.toml").read_text() == "mode-specific"


def test_port_collision_and_partial_tunnel_configuration_fail_before_launch():
    with pytest.raises(ValueError, match="distinct"):
        deployment.service_plan(deployment.arguments(["--online-port", "7862"]))
    with pytest.raises(SystemExit):
        deployment.arguments(["--frp-config", "private.ini"])


def test_stopping_bundle_leaves_unrelated_process_alive():
    import subprocess
    import sys
    managed = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    unrelated = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        deployment.stop_children([managed])
        assert managed.poll() is not None
        assert unrelated.poll() is None
    finally:
        for child in [managed, unrelated]:
            if child.poll() is None:
                child.terminate()
            child.wait(timeout=5)


@pytest.fixture
def readiness_server():
    import json
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    responses = {
        "/health": (200, {"success": True}),
        "/ready": (200, {"ready": True}),
        "/api/chat/agent-execution-options": (200, {"harnesses": [], "models": [], "combinations": []}),
        "/api/chat/science-goals/catalog?view=composer": (200, {"drivers": [], "execution": {}}),
        "/api/report/options": (200, {"models": [], "analyses": [], "chapters": []}),
        "/api/model-platform/catalog?limit=1": (200, {"items": [], "categories": {}, "total": 0}),
        "/api/rsi-plaza/cases?limit=1": (200, {"items": [], "total": 0}),
    }
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append(self.path)
            status, body = responses.get(self.path, (404, {}))
            payload = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_port, responses, requests
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@pytest.mark.parametrize("endpoint", [
    "/api/chat/agent-execution-options",
    "/api/chat/science-goals/catalog?view=composer",
    "/api/report/options",
    "/api/model-platform/catalog?limit=1",
    "/api/rsi-plaza/cases?limit=1",
])
def test_health_success_does_not_hide_broken_workspace_catalog(readiness_server, endpoint):
    port, responses, requests = readiness_server
    original = responses[endpoint]
    responses[endpoint] = (500, {"detail": "ImportError"})
    assert not deployment.service_ready(port, "api")
    assert endpoint in requests
    responses[endpoint] = original
    assert deployment.service_ready(port, "api")


def test_initial_installation_can_start_before_api_keys_are_configured(readiness_server):
    port, responses, requests = readiness_server
    assert deployment.service_ready(port, "api")
    assert requests == list(responses)


@pytest.mark.parametrize("endpoint,body", [
    ("/health", []),
    ("/ready", {"ready": False}),
    ("/ready", {"ready": 1}),
    ("/api/chat/agent-execution-options", {"success": True}),
    ("/api/chat/science-goals/catalog?view=composer", None),
    ("/api/report/options", {"models": [], "analyses": [], "chapters": {}}),
    ("/api/model-platform/catalog?limit=1", {"items": [], "categories": {}, "total": True}),
    ("/api/rsi-plaza/cases?limit=1", {"items": [], "total": "0"}),
])
def test_malformed_catalog_is_not_ready(readiness_server, endpoint, body):
    port, responses, _ = readiness_server
    responses[endpoint] = (200, body)
    assert not deployment.service_ready(port, "api")


def test_mcp_readiness_does_not_request_web_catalogs(readiness_server):
    port, responses, requests = readiness_server
    responses["/health"] = (200, {"status": "ready"})
    assert deployment.service_ready(port, "mcp")
    assert requests == ["/health"]


def test_deployment_identity_tracks_source_and_frontend_without_credentials(tmp_path, monkeypatch):
    import hashlib
    import subprocess

    root = tmp_path / "release"
    root.mkdir()
    dist = tmp_path / "frontend"
    dist.mkdir()
    (dist / "index.html").write_text("fixture frontend")
    (root / "app.py").write_text("version = 1\n")
    for args in (("init",), ("add", "app.py"),
                 ("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-m", "fixture")):
        subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)
    monkeypatch.setenv("DMX_API_KEY", "synthetic-do-not-record")
    first = deployment.deployment_identity(dist, root)
    assert len(first["source_revision"]) == 40
    assert first["source_dirty"] is False
    assert first["frontend_index_sha256"] == hashlib.sha256(b"fixture frontend").hexdigest()
    assert "synthetic-do-not-record" not in str(first)
    (root / "app.py").write_text("version = 2\n")
    (dist / "index.html").write_text("second frontend")
    second = deployment.deployment_identity(dist, root)
    assert second["source_revision"] == first["source_revision"]
    assert second["source_dirty"] is True
    assert second["frontend_index_sha256"] != first["frontend_index_sha256"]


def test_source_archive_can_start_without_a_git_repository(tmp_path):
    root, dist = tmp_path / "release", tmp_path / "frontend"
    root.mkdir(); dist.mkdir()
    (dist / "index.html").write_text("fixture")
    identity = deployment.deployment_identity(dist, root)
    assert identity["source_revision"] is None
    assert identity["source_dirty"] is None
    assert len(identity["frontend_index_sha256"]) == 64


def test_readiness_diagnostic_identifies_endpoint_without_response_content(readiness_server):
    port, responses, _ = readiness_server
    endpoint = "/api/report/options"
    responses[endpoint] = (500, {"detail": "private configuration must not be logged"})
    failure = deployment.readiness_failure(port, "api")
    assert failure == {"path": endpoint, "reason": "HTTP 500"}
    assert "private" not in str(failure)


def test_readiness_rejects_oversized_response(readiness_server):
    port, responses, _ = readiness_server
    responses["/health"] = (200, {"success": True, "padding": "x" * deployment._MAX_READINESS_BYTES})
    assert deployment.readiness_failure(port, "api") == {"path": "/health", "reason": "invalid JSON response"}


def test_failed_catalog_prevents_tunnel_and_records_startup_failure(tmp_path, monkeypatch):
    import json

    dist = tmp_path / "frontend"
    dist.mkdir()
    (dist / "index.html").write_text("fixture")
    runtime = tmp_path / "runtime"
    plan = {"mode": "online", "port": 46001, "mcp_port": 46002,
            "runtime": runtime / "online", "command": ["fixture-service"], "env": {}}
    monkeypatch.setattr(deployment, "service_plan", lambda args: [plan])
    monkeypatch.setattr(deployment, "prepare_harness_home", lambda plan: None)
    monkeypatch.setattr(deployment, "deployment_identity", lambda dist: {"source_revision": "fixture"})
    monkeypatch.setattr(deployment, "remember_children", lambda *args: None)
    monkeypatch.setattr(deployment.signal, "signal", lambda *args: None)
    clock = iter([0, 121])
    monkeypatch.setattr(deployment.time, "monotonic", lambda: next(clock))

    class Socket:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def setsockopt(self, *args): pass
        def bind(self, *args): pass

    class Process:
        pid = 12345
        def poll(self): return None

    launched, stopped = [], []
    monkeypatch.setattr(deployment.socket, "socket", lambda: Socket())
    monkeypatch.setattr(deployment.subprocess, "Popen", lambda command, **kwargs: (launched.append(command), Process())[1])
    monkeypatch.setattr(deployment, "stop_children", lambda children, owned: stopped.extend(children))
    failure = {"path": "/api/report/options", "reason": "HTTP 500"}
    monkeypatch.setattr(deployment, "readiness_failure", lambda port, kind: failure if kind == "api" else None)
    with pytest.raises(RuntimeError, match=r"api:46001 /api/report/options.*HTTP 500"):
        deployment.main(["--mode", "online", "--runtime-root", str(runtime),
                         "--frontend-dist", str(dist), "--frp-executable", str(tmp_path / "frpc"),
                         "--frp-config", str(tmp_path / "frpc.ini")])
    assert launched == [["fixture-service"]]
    assert len(stopped) == 1
    state = json.loads((runtime / "services/deployment.json").read_text())
    assert state["status"] == "failed"
    assert state["pending_checks"] == [{"port": 46001, "kind": "api", **failure}]


def test_queue_gate_applies_only_to_shared_single_slot_allocations(tmp_path):
    args = deployment.arguments(["--runtime-root", str(tmp_path)])
    paths = [plan["env"]["VENUS_SHARED_GPU_GATE"] for plan in deployment.service_plan(args, {})]
    assert paths == [str(tmp_path / "services/gpu.lock")] * 2
    for plan in deployment.service_plan(args, {"VENUS_QUEUE_GPU_SLOTS": "2"}):
        assert "VENUS_SHARED_GPU_GATE" not in plan["env"]


def test_lightweight_readiness_detects_queue_failure_without_loading_catalogs(readiness_server):
    port, responses, requests = readiness_server
    responses["/ready"] = (503, {"ready": False})
    failure = deployment.readiness_failure(port, "api", lightweight=True)
    assert failure["path"] == "/ready" and requests == ["/ready"]
    assert not deployment.service_ready(port, "api")
    responses["/ready"] = (200, {"ready": True})
    assert deployment.readiness_failure(port, "api", lightweight=True) is None


def test_supervisor_backoff_is_independent_and_recovers():
    from types import SimpleNamespace

    dead = SimpleNamespace(poll=lambda: 1)
    healthy = SimpleNamespace(poll=lambda: None)
    supervisor = deployment.ServiceRetries()
    starts = []

    def start():
        starts.append(True)
        if len(starts) == 1:
            raise OSError()
        return healthy

    for timestamp in (0, .5, 1, 2, 3):
        assert supervisor.tick(dead, timestamp, start) is dead
    assert len(starts) == 1
    assert supervisor.tick(dead, 4, start) is healthy
    assert supervisor.restarts == 1
    for timestamp in (5, 65):
        assert supervisor.tick(healthy, timestamp, start) is healthy
    assert supervisor.failures == 0 and len(starts) == 2


@pytest.mark.parametrize("blocked", ["api", "mcp"])
def test_public_pair_must_be_ready_but_local_may_still_be_warming(tmp_path, monkeypatch, blocked):
    """Record launch order without binding a socket, starting FRP or reading its config."""
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("fixture")
    runtime = tmp_path / "runtime"
    plans = [
        dict(mode=mode, port=port, mcp_port=port + 1, runtime=runtime / mode, command=[mode], env={})
        for mode, port in [("online", 47001), ("local", 47003)]
    ]
    events = []
    ready = set()

    class Socket:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def setsockopt(self, *args): pass
        def bind(self, *args): pass

    class Process:
        pid = 12345
        def poll(self): return None

    def probe(port, kind):
        events.append(port)
        if (port <= 47002 and kind == blocked and events.count(port) == 1
                or port == 47003 and events.count(port) <= 2):
            return {"path": "/ready", "reason": "warming"}
        ready.add(port)
        return None

    def launch(command, *args, **kwargs):
        if command[0] not in ("local", "online"):
            events.append("frp")
            assert ready == {47001, 47002, 47004}
        return Process()

    def monitor(children, starters, owned, state, *args):
        assert len(children) == len(starters) == 3
        assert state["status"] == "ready" and not state["pending_checks"]
        events.append("all ready")

    monkeypatch.setattr(deployment, "service_plan", lambda args: plans)
    monkeypatch.setattr(deployment, "prepare_harness_home", lambda plan: None)
    monkeypatch.setattr(deployment, "deployment_identity", lambda dist: {})
    monkeypatch.setattr(deployment, "remember_children", lambda *args: None)
    monkeypatch.setattr(deployment, "stop_children", lambda *args: None)
    monkeypatch.setattr(deployment, "monitor_services", monitor)
    monkeypatch.setattr(deployment, "launch_child", launch)
    monkeypatch.setattr(deployment, "readiness_failure", probe)
    monkeypatch.setattr(deployment.socket, "socket", lambda: Socket())
    monkeypatch.setattr(deployment.signal, "signal", lambda *args: None)
    monkeypatch.setattr(deployment.time, "sleep", lambda delay: None)
    deployment.main(["--mode", "both", "--runtime-root", str(runtime), "--frontend-dist", str(dist),
                     "--frp-executable", str(tmp_path / "frpc"), "--frp-config", str(tmp_path / "private.ini")])
    assert events.count("frp") == 1
    assert events[-4:] == ["frp", 47003, 47003, "all ready"]


def test_documented_online_defaults_match_backend(monkeypatch):
    """Read the public tables against a deployment with no quota overrides."""
    import re
    from datetime import date, datetime, time, timedelta, timezone

    from backend.compute.admission import ComputeStore
    from backend.web_v2 import online_access, upload_limits

    root = Path(__file__).resolve().parents[2]
    monkeypatch.setenv("WEBUI_V2_MODE", "online")
    chat = "WEBUI_V2_ONLINE_DAILY_CHAT_LIMIT"
    prediction = "WEBUI_V2_ONLINE_DAILY_PREDICTION_LIMIT"
    zone = "VENUS_QUOTA_TIMEZONE"
    for key in (chat, prediction, zone):
        monkeypatch.delenv(key, raising=False)

    # A Windows checkout need not have the IANA database installed.
    zones = []

    def capture_zone(name):
        zones.append(name)
        return timezone.utc

    monkeypatch.setattr(online_access, "ZoneInfo", capture_zone)
    today, reset = online_access.AccessStore.day()
    midnight = datetime.fromisoformat(reset)
    assert midnight.date() == date.fromisoformat(today) + timedelta(days=1)
    assert midnight.time() == time.min
    conversations = online_access.AccessStore.limit()
    predictions = ComputeStore.limit("prediction")
    file_limit = upload_limits.upload_limit()
    monkeypatch.setenv("WEBUI_V2_MODE", "local")
    assert upload_limits.upload_limit() is None

    def online_cell(path, label):
        rows = (root / path).read_text(encoding="utf-8").splitlines()
        cells = [line.split("|")[2].strip() for line in rows if line.startswith(f"| {label} |")]
        assert len(cells) == 1, (path, label)
        return cells[0]

    for key, expected in ((chat, conversations), (prediction, predictions), (zone, zones[0])):
        assert online_cell("docs/online-access.md", f"`{key}`") == f"`{expected}`"
    for path, starts, runs, files in (
        ("README.md", "New conversations", "Model predictions", "File uploads"),
        ("README_CN.md", "新对话", "模型预测", "文件上传"),
    ):
        for row, expected in ((starts, conversations), (runs, predictions)):
            assert re.findall(r"\d+", online_cell(path, row)) == [str(expected)], (path, row)
        limits = re.findall(r"(\d+) MiB", online_cell(path, files))
        assert [int(size) * 1024**2 for size in limits] == [file_limit], path
        assert f"`{zones[0]}`" in (root / path).read_text(encoding="utf-8")
    guide = (root / "docs/online-access.md").read_text(encoding="utf-8")
    assert re.findall(r"(\d+) MiB per file", guide) == [str(file_limit // 1024**2)]
    assert re.findall(r"(\d+) model predictions per day", guide) == [str(predictions)]


def test_documented_researcher_attachments_match_report_limit(tmp_path, monkeypatch):
    import re

    from backend.web_v2 import research_materials

    def resolve(root, owner, identity):
        return dict(id=identity, name="example.md", bytes=1, sha256="a" * 64, extraction={}, text="x"), None

    monkeypatch.setattr(research_materials, "resolve", resolve)
    root = Path(__file__).resolve().parents[2]
    for path, pattern in (
        ("README.md", r"(\d{1,3}) supporting files per report"),
        ("README_CN.md", r"每份报告最多可附 (\d{1,3}) 份材料"),
        ("docs/online-access.md", r"(\d{1,3}) \[supporting files\]"),
    ):
        counts = re.findall(pattern, (root / path).read_text(encoding="utf-8"))
        assert len(counts) == 1, path
        count = int(counts[0])
        inputs = [f"{i:032x}" for i in range(count + 1)]
        assert len(research_materials.sources(tmp_path, "visitor", inputs[:-1], "job")) == count
        with pytest.raises(ValueError, match="distinct materials"):
            research_materials.sources(tmp_path, "visitor", inputs, "job")
