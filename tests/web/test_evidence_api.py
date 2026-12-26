"""ASGI checks for isolated, opt-in desktop and quota-bound online notebooks."""

import io
import json
import sys
from types import SimpleNamespace
import zipfile

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from backend.web_v2 import evidence_api as api, online_access, research_report

BASE = "http://127.0.0.1:8123"
URL = "/api/chat/sessions/first/evidence"
OTHER = "/api/chat/sessions/other/evidence"
AGENT = {"step": "agent", "topic": "review_indexing"}
SCIENTIST = {"step": "scientist", "topic": "open_access"}
HEADERS = {"Origin": BASE, "X-Session-Access-Token": "owner-token"}


class Notebook:
    def __init__(self):
        self.runs = {}
        self.calls = []

    def list_runs(self, directory):
        return list(self.runs.get(directory, {}).values())

    def execute(self, directory, step, topic, parent_id, *, complete, model, admit=None):
        if admit is not None:
            admit()
        self.calls.append((directory, step, topic, parent_id, model))
        identity = f"{len(self.calls):032x}"
        row = {"id": identity, "topic": topic, "step": step, "model": model,
               "status": "complete", "summary": "A reproducible observation",
               "created_at": "2026-01-01T12:00:00Z", "route": "desktop",
               "total_tokens": None, "api_key": "never serialize this"}
        if complete:
            receipt = {}
            answer = complete("trusted notebook prompt", ("summary",), receipt)
            row.update(route="free", summary=json.loads(answer)["summary"], **receipt)
        self.runs.setdefault(directory, {})[identity] = row
        return row

    def bundle(self, directory, run_id):
        if run_id not in self.runs.get(directory, {}):
            raise FileNotFoundError("private storage path")
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as output:
            output.writestr("report.md", self.runs[directory][run_id]["summary"])
        return stream.getvalue()


@pytest.fixture
def site(tmp_path, monkeypatch):
    for name in ("VENUS_EVIDENCE_DESKTOP", "VENUS_EVIDENCE_FREE_MODEL", "WEBUI_V2_MODE",
                 "WEBUI_V2_PUBLIC_ORIGIN", "VENUS_TRUSTED_PROXIES"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("VENUS_ACCESS_DB", str(tmp_path / "quota.sqlite3"))
    monkeypatch.setenv("WEBUI_V2_ONLINE_DAILY_CHAT_LIMIT", "1")
    notebook = Notebook()
    monkeypatch.setattr(api, "_notebook", lambda: notebook)
    state = SimpleNamespace(online=False, notebook=notebook, owner="visitor-a", path=tmp_path)
    monkeypatch.setattr(online_access, "online", lambda: state.online)

    # Replace just the chat store and its dependencies, which require a Linux
    # worker. The router, mode guards, quota store and transport run normally.
    async def get_session(sid):
        if sid not in {"first", "other"}:
            raise HTTPException(404)
        return {"session_id": sid, "owner_key": state.owner}

    def assert_access(row, request):
        if request.headers.get("x-visitor") == "other":
            raise HTTPException(403)

    def assert_token(row, request):
        if request.headers.get("x-session-access-token") != "owner-token":
            raise HTTPException(401)

    shared = SimpleNamespace(
        _get_session_or_404=get_session, _assert_session_access=assert_access,
        _assert_session_token=assert_token, _runtime_mode=lambda: "online" if state.online else "local"
    )
    runtime = SimpleNamespace(_SESSION_DB_PATH=tmp_path / "sessions.sqlite3")
    monkeypatch.setitem(sys.modules, "backend.web_v2.chat_api", SimpleNamespace(_shared=shared))
    monkeypatch.setitem(sys.modules, "backend.web_v2.chat_api._hooks_runtime", runtime)
    app = FastAPI()
    app.include_router(api.router, prefix="/api/chat")
    state.app = app
    with TestClient(app, base_url=BASE, client=("127.0.0.1", 17777), headers=HEADERS) as client:
        state.client = client
        yield state


def test_opt_in_is_explicit_and_modes_never_fall_back(site, monkeypatch):
    for mode in (False, True):
        site.online = mode
        if mode:
            monkeypatch.setenv("VENUS_EVIDENCE_DESKTOP", "1")
        r = site.client.get(URL)
        assert r.json() == {"enabled": False, "route": "free" if mode else "desktop",
                            "model": "", "steps": [], "runs": []}
        assert site.client.post(URL, json=AGENT).status_code == 403
        assert site.client.get(URL + "/" + "a"*32 + "/bundle").status_code == 404
    site.online = False
    monkeypatch.setenv("WEBUI_V2_MODE", "online")
    assert site.client.post(URL, json=AGENT).status_code == 403
    assert not site.notebook.calls


@pytest.mark.parametrize("headers", [
    {"Origin": "http://unrelated.example"},
    {"Host": "unrelated.example", "Origin": "http://unrelated.example"},
    {"Origin": "http://127.0.0.1:7777"},
    {"Origin": "null"},
    {"Sec-Fetch-Site": "cross-site"},
    {"X-Forwarded-For": "127.0.0.1"},
    {"X-Forwarded-Host": "localhost"},
    {"Forwarded": "for=127.0.0.1"},
    {"Via": "1.1 proxy"},
    {"X-Real-IP": "127.0.0.1"},
])
def test_desktop_requires_direct_origin_on_all_routes(site, monkeypatch, headers):
    monkeypatch.setenv("VENUS_EVIDENCE_DESKTOP", "1")
    client = site.client
    assert client.get(URL, headers=headers).status_code == 403
    assert client.post(URL, json=AGENT, headers=headers).status_code == 403
    assert client.get(URL + "/" + "a"*32 + "/bundle", headers=headers).status_code == 403
    assert not site.notebook.calls


def test_desktop_token_and_peer(site, monkeypatch):
    monkeypatch.setenv("VENUS_EVIDENCE_DESKTOP", "1")
    client = site.client
    assert client.get(URL, headers={"X-Session-Access-Token": ""}).status_code == 401
    assert client.post(URL, json=AGENT, headers={"Origin": ""}).status_code == 403
    assert client.get(URL.replace("first", "missing")).status_code == 404
    with TestClient(site.app, base_url=BASE, headers=HEADERS, client=("192.0.2.1", 5555)) as remote:
        assert remote.post(URL, json=AGENT).status_code == 403
    assert not site.notebook.calls


def test_local_execution_history_bundle_and_isolation(site, monkeypatch):
    monkeypatch.setenv("VENUS_EVIDENCE_DESKTOP", "1")
    client = site.client
    info = client.get(URL).json()
    assert info["steps"] == ["agent", "scientist", "researcher"]
    assert info["model"] == "gpt-6.3-astra"
    run = client.post(URL, json=SCIENTIST).json()
    assert run["step"] == "scientist" and run["route"] == "desktop"
    assert "api_key" not in run and run["total_tokens"] is None
    assert site.notebook.calls[0][0].is_relative_to(site.path)
    assert client.get(URL).json()["runs"] == [run]
    suffix = "/" + run["id"] + "/bundle"
    bundle = client.get(URL + suffix)
    assert bundle.headers["content-type"] == "application/zip"
    assert "no-store" in bundle.headers["cache-control"]
    with zipfile.ZipFile(io.BytesIO(bundle.content)) as archive:
        assert archive.read("report.md").decode() == run["summary"]
    assert client.get(OTHER).json()["runs"] == []
    assert client.get(OTHER + suffix).status_code == 404
    assert client.get(URL + "/malformed/bundle").status_code == 404
    assert client.get(URL + suffix, headers={"X-Visitor": "other"}).status_code == 403
    site.owner = "visitor-b"
    assert client.get(URL).json()["runs"] == []
    assert client.get(URL + suffix).status_code == 404


def test_invalid_or_unbounded_user_input_is_rejected(site, monkeypatch):
    monkeypatch.setenv("VENUS_EVIDENCE_DESKTOP", "1")
    for patch in [{"topic": "other"}, {"step": "command"}, {"model": "model"},
                  {"prompt": "untrusted text"}, {"parent_id": "../evidence"}]:
        assert site.client.post(URL, json={**AGENT, **patch}).status_code == 422
    assert site.client.post(URL, json={**AGENT, "step": "researcher"}).status_code == 400
    assert site.client.post(URL, json={**AGENT, "parent_id": "f"*32}).status_code == 400
    assert not site.notebook.calls


def test_three_steps_use_real_snapshot_evaluation_and_archive(site, monkeypatch):
    from agent.scientist.evidence_lab import notebook

    monkeypatch.setenv("VENUS_EVIDENCE_DESKTOP", "1")
    monkeypatch.setattr(api, "_notebook", lambda: notebook)
    policy = {"partitions": ["field+words", "field+colon", "words+question", "question+colon"],
              "quantile": 0.5, "prior": 25, "risk": 0.2, "threshold": 0.1}
    calls = []

    def request(row, prompt, fields, *, evidence):
        assert evidence and row["requested"] == "gpt-6.3-astra"
        calls.append(row["stage"])
        row.update(input_tokens=13, output_tokens=4, total_tokens=17)
        answer = {key: f"Test {key} about indexing." for key in fields}
        if "program" in fields:
            answer["program"] = json.dumps(policy)
        return json.dumps(answer)

    monkeypatch.setattr(notebook.desktop, "request", request)
    c = site.client
    agent = c.post(URL, json=AGENT).json()
    assert agent["status"] == "complete"
    proposal = {**AGENT, "step": "scientist", "parent_id": agent["id"]}
    assert c.post(OTHER, json=proposal).status_code == 404
    scientist = c.post(URL, json=proposal).json()
    assert scientist["status"] == "complete" and scientist["decision"]
    report = c.post(URL, json={**AGENT, "step": "researcher", "parent_id": scientist["id"]}).json()
    assert report["status"] == "complete"
    assert calls == ["agent", "scientist", "researcher"]
    records = c.get(URL).json()["runs"]
    assert {r["id"] for r in records} == {agent["id"], scientist["id"], report["id"]}
    assert {r["step"]: r["generation"] for r in records} == {"agent": 0, "scientist": 1, "researcher": 1}
    assert all(r["total_tokens"] == 17 for r in records)
    result = c.get(URL + "/" + report["id"] + "/bundle")
    with zipfile.ZipFile(io.BytesIO(result.content)) as archive:
        assert b"Paired Brier gain" in archive.read("README.md")
        prefix = f"history/{scientist['id']}/"
        assert json.loads(archive.read(prefix + "predictions.json"))
        assert json.loads(archive.read(prefix + "run.json"))["decision"] == scientist["decision"]
        assert f"history/{agent['id']}/usage.json" in json.loads(archive.read("manifest.json"))
        assert all(b"owner-token" not in archive.read(name) for name in archive.namelist())


@pytest.mark.parametrize(("error", "status"), [(ValueError, 400), (RuntimeError, 409), (OSError, 503)])
def test_error_details_remain_private(site, monkeypatch, error, status):
    monkeypatch.setenv("VENUS_EVIDENCE_DESKTOP", "1")

    def fail(*args, **kwargs):
        raise error("private provider data")

    monkeypatch.setattr(site.notebook, "execute", fail)
    response = site.client.post(URL, json=AGENT)
    assert response.status_code == status and "private provider data" not in response.text


def test_online_rejects_unknown_and_nonfree_models(site, monkeypatch):
    from agent.harness import catalog
    site.online = True
    monkeypatch.setenv("VENUS_EVIDENCE_FREE_MODEL", "https://not-a-catalog-id")
    assert not site.client.get(URL).json()["enabled"]
    monkeypatch.setenv("VENUS_EVIDENCE_FREE_MODEL", "paid")
    monkeypatch.setattr(research_report, "model_option", lambda _: (SimpleNamespace(binding=object()), ""))
    monkeypatch.setattr(catalog, "free_model", lambda _: False)
    assert site.client.post(URL, json=AGENT).status_code == 403
    assert not site.notebook.calls


def test_online_free_only_quota_and_parent_binding(site, monkeypatch):
    from agent.harness import catalog
    site.online = True
    monkeypatch.setenv("WEBUI_V2_ONLINE_DAILY_CHAT_LIMIT", "2")
    monkeypatch.setenv("VENUS_EVIDENCE_DESKTOP", "1")
    monkeypatch.setenv("VENUS_EVIDENCE_FREE_MODEL", "free-option")
    option = SimpleNamespace(binding=SimpleNamespace(model="org/example:free", protocol="chat_completions"))
    monkeypatch.setattr(research_report, "model_option", lambda _: (option, ""))
    monkeypatch.setattr(catalog, "free_model", lambda b: b.model.endswith(":free"))
    receipts = []

    async def complete(identity, messages, output_tokens, *, on_usage):
        assert identity == "free-option" and output_tokens == 4096
        assert messages[-1]["content"] == "trusted notebook prompt"
        receipts.append(identity)
        on_usage({"prompt_tokens": 11, "completion_tokens": 5, "cost": 0.0})
        return '{"summary":"verified"}', False

    monkeypatch.setattr(research_report, "complete", complete)
    c = site.client
    info = c.get(URL).json()
    assert info["route"] == "free" and info["steps"] == ["agent", "researcher"]
    assert c.post(URL, json=SCIENTIST).status_code == 403
    assert c.post(URL, json=AGENT, headers={"Origin": "https://unknown.example"}).status_code == 403
    result = c.post(URL, json=AGENT).json()
    assert result["summary"] == "verified" and result["total_tokens"] == 16
    summary = {**AGENT, "step": "researcher", "parent_id": result["id"]}
    assert c.post(OTHER, json=summary).status_code == 400
    assert c.post(URL, json={**summary, "topic": "open_access"}).status_code == 400
    assert c.post(URL, json=summary).status_code == 200
    assert c.post(URL, json=AGENT).status_code == 429
    assert c.post(URL, json=summary).status_code == 429
    assert c.post(OTHER, json=AGENT).status_code == 429
    assert len(c.get(URL).json()["runs"]) == 2
    assert c.get(URL + "/" + result["id"] + "/bundle").status_code == 200
    assert receipts == ["free-option", "free-option"]
    site.online = False
    assert c.get(URL).json()["runs"] == []


def test_private_notebooks_reject_generic_artifact_download(site, monkeypatch):
    from backend.web_v2.online_visibility import guard_generic_file

    monkeypatch.setenv("VENUSFACTORY_SESSION_DB_PATH", str(site.path / "sessions.sqlite3"))
    monkeypatch.setenv("VENUS_EVIDENCE_DESKTOP", "1")
    site.client.post(URL, json=AGENT).raise_for_status()
    directory = site.notebook.calls[0][0]
    for mode in ("local", "online"):
        monkeypatch.setenv("WEBUI_V2_MODE", mode)
        with pytest.raises(FileNotFoundError):
            guard_generic_file(directory / "report.md")


@pytest.mark.parametrize(("cost", "result"), [(0, 200), (0.1, 400), (None, 400)])
def test_online_transport_demands_attested_zero_cost(site, monkeypatch, cost, result):
    """Only the credential, scheduler and network boundary are replaced here."""
    from contextlib import asynccontextmanager
    import httpx
    from agent.harness import catalog
    from agent.rsi.engine import model_access, openrouter_policy

    site.online = True
    monkeypatch.setenv("VENUS_EVIDENCE_FREE_MODEL", "example")
    monkeypatch.delenv("VENUS_USAGE_DB", raising=False)
    binding = SimpleNamespace(model="org/example:free", protocol="chat_completions",
                              base_url="https://openrouter.ai/api/v1")
    option = SimpleNamespace(binding=binding, max_output_tokens=1536, inference_controls=None)
    monkeypatch.setattr(research_report, "model_option", lambda _: (option, "fixture"))
    monkeypatch.setattr(catalog, "free_model", lambda b: b == binding)
    admissions = []
    monkeypatch.setattr(model_access, "authorize_model", lambda **context: admissions.append(context))

    @asynccontextmanager
    async def resource(*args, **kwargs):
        yield

    monkeypatch.setitem(sys.modules, "backend.scheduler", SimpleNamespace(resource_slot=resource))

    def serve(request):
        body = json.loads(request.content)
        assert body["provider"] == openrouter_policy.PROVIDER
        assert body["usage"] == {"include": True}
        assert body["max_tokens"] == 1536
        assert body["model"] == binding.model
        return httpx.Response(200, json={
            "model": binding.model,
            "usage": {"prompt_tokens": 37, "completion_tokens": 3, "cost": cost},
            "choices": [{"message": {"content": '{"summary":"verified"}'}, "finish_reason": "stop"}],
        })

    original = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient",
                        lambda **kwargs: original(transport=httpx.MockTransport(serve), **kwargs))
    response = site.client.post(URL, json=AGENT)
    assert response.status_code == result
    assert len(admissions) == 1 and admissions[0]["output_tokens"] == 1536
    if result == 200:
        assert response.json()["total_tokens"] == 40
    else:
        assert "verified" not in response.text
