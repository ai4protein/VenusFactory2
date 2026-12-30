"""Online selection uses real admission and quotas without making provider calls."""
import asyncio
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.web_v2 import agent_execution, online_access
from backend.web_v2.chat_api import messages
from backend.web_v2.online_access import AccessStore, VisitorMiddleware


@pytest.fixture
def client(tmp_path, monkeypatch, durable_chat_driver, native_harness_paths):
    monkeypatch.setenv('WEBUI_V2_MODE', 'online')
    monkeypatch.setenv('WEBUI_V2_ONLINE_DAILY_CHAT_LIMIT', '3')
    # A test run may cross midnight; quota admission here stays on one day.
    monkeypatch.setattr(AccessStore, 'day', staticmethod(lambda: ('2030-01-01', '2030-01-02T00:00:00+00:00')))
    monkeypatch.setenv('VENUS_ACCESS_DB', str(tmp_path / 'access.sqlite3'))
    monkeypatch.setenv('DMXAPI_API_KEY', 'test-placeholder')
    monkeypatch.setenv('OPENROUTER_API_KEY', 'test-placeholder')
    monkeypatch.setattr(messages, '_runtime_mode', lambda: 'online')
    monkeypatch.setattr(online_access, 'online', lambda: True)
    states, locks = {}, {}
    async def state(sid):
        return states.setdefault(sid, {'session_id': sid, 'history': []})
    async def lock(sid):
        return locks.setdefault(sid, asyncio.Lock())
    async def noop(*args): pass
    async def stream(state, text, paths, **kwargs):
        state['last_user_text'] = text
        state['last_attachment_paths'] = paths
        yield 'event: done\ndata: {}\n\n'
    # The executable/runtime is irrelevant to HTTP admission; model resolution,
    # credential checks, selected-profile freezing and quota transactions are real.
    paths = native_harness_paths("1.0.0")
    monkeypatch.setattr(agent_execution, "runtime_paths", lambda: paths)
    real_catalog = agent_execution.catalog
    def catalog():
        cat = real_catalog()
        cat.registry = SimpleNamespace(
            specs=cat.registry.specs,
            preflight=lambda *args, **kwargs: {'ready': True, 'reasons': []},
        )
        return cat
    monkeypatch.setattr(agent_execution, 'catalog', catalog)
    monkeypatch.setattr(messages, '_get_session_or_404', state)
    monkeypatch.setattr(messages, '_get_lock', lock)
    monkeypatch.setattr(messages, '_assert_session_access', lambda *_: None)
    monkeypatch.setattr(messages, '_assert_no_goal', noop)
    monkeypatch.setattr(messages, '_set_cancel', noop)
    monkeypatch.setattr(messages, '_record_access_event', lambda *_: None)
    monkeypatch.setattr(messages, '_stream_agent', stream)
    durable_chat_driver(SimpleNamespace(get=state, save=noop))
    app = FastAPI()
    app.add_middleware(VisitorMiddleware)
    app.include_router(messages.router, prefix='/api/chat')
    from backend.web_v2.access_api import router
    app.include_router(router)
    with TestClient(app) as http:
        yield http, states


@pytest.mark.parametrize('harness', ['kimi-code', 'deepseek-harness', 'codex', 'claude-code'])
def test_online_selection_is_used_and_shares_quota(client, harness):
    http, states = client
    options = http.get('/api/chat/agent-execution-options').json()
    assert next(h for h in options['harnesses'] if h['id'] == harness)['ready']
    free_models = {m['id'] for m in options['models'] if m['free']}
    model = next(c['model_id'] for c in options['combinations']
                 if c['harness'] == harness and c['ready'] and c['model_id'] in free_models)
    selection = {'harness': harness, 'model_id': model}
    url = '/api/chat/sessions/one/messages/stream'
    assert http.post(url, json={'text': ' ', 'execution': selection}).status_code == 400
    assert http.get('/api/quota').json()['used'] == 0
    payload = {'text': 'Describe protein solubility.', 'execution': selection}
    assert http.post(url, json=payload).status_code == 200
    assert states['one']['agent_execution']['selection'] == selection
    assert states['one']['agent_execution']['profile']['model']['model']
    assert http.post(url, json=payload).status_code == 200
    assert http.post('/api/chat/sessions/one/messages/retry/stream').status_code == 200
    assert http.get('/api/quota').json()['used'] == 1
    for sid in ['two', 'three']:
        assert http.post(f'/api/chat/sessions/{sid}/messages/stream', json=payload).status_code == 200
    assert http.post('/api/chat/sessions/four/messages/stream', json=payload).status_code == 429
    assert http.post(url, json=payload).status_code == 200


def test_online_rejects_paid_unregistered_and_unconfigured_models(client, monkeypatch):
    http, states = client
    monkeypatch.setenv('OPENAI_API_KEY', 'test-paid-key-is-not-enough')
    endpoint = '/api/chat/sessions/rejected/messages/stream'
    for mid in ['openai-official', 'dmx-u2-free', 'unregistered-model']:
        r = http.post(endpoint, json={'text': 'hello', 'execution': {'harness': 'deepseek-harness', 'model_id': mid}})
        assert r.status_code == 409
    monkeypatch.delenv('OPENROUTER_API_KEY')
    r = http.post(endpoint, json={'text': 'hello', 'execution': {'harness': 'deepseek-harness', 'model_id': 'or-nvidia-nemotron-3-5-lightning-free'}})
    assert r.status_code == 409
    assert http.get('/api/quota').json()['used'] == 0
    assert 'agent_execution' not in states['rejected']


def test_admitted_session_uses_original_release_after_activation(client, monkeypatch, native_harness_paths):
    http, states = client
    pair = next(c for c in http.get("/api/chat/agent-execution-options").json()["combinations"]
                if c["harness"] == "codex" and c["ready"])
    selected = {k: pair[k] for k in ("model_id", "harness")}
    def ask(session):
        return http.post("/api/chat/sessions/" + session + "/messages/stream",
                         json={"text": "Hello", "execution": selected})
    assert ask("first").status_code == 200
    original = states["first"]["agent_execution"]["runtime"]
    assert original["version"] == "1.0.0"
    newer = native_harness_paths("2.0.0")
    monkeypatch.setattr(agent_execution, "runtime_paths", lambda: newer)
    assert ask("first").status_code == 200
    assert states["first"]["agent_execution"]["runtime"] == original
    assert ask("second").status_code == 200
    assert states["second"]["agent_execution"]["runtime"]["version"] == "2.0.0"
    assert "paths" not in agent_execution.public_execution(states["first"])


@pytest.mark.parametrize("code", [
    "upstream_rate_limited", "upstream_timeout", "model_response_empty",
    "model_access_401", "model_access_403", "model_unavailable", "model_response_invalid",
])
def test_public_failure_survives_worker_to_http_reload(code, tmp_path):
    from agent.harness.failure_summary import public_failure
    from agent.session_store import SqliteBackend, persistable_state
    from backend.web_v2.chat_api._shared import _agent_failure_code

    state = {"status": "error", "agent_failure_code": code}
    path = str(tmp_path / "sessions.db")

    def close(store):
        if hasattr(store, "close"):
            store.close()
        else:
            store._get_conn().close()
            store._conn.close()

    writer = SqliteBackend(path)
    writer.upsert("unit", "fixture", persistable_state(state))
    close(writer)
    reader = SqliteBackend(path)
    try:
        assert _agent_failure_code(reader.load("unit")) == code
    finally:
        close(reader)
    assert _agent_failure_code({**state, "status": "completed"}) == ""
    # Jobs completed by earlier workers persisted the public message alone.
    message = public_failure(tmp_path / "absent.jsonl", code)["message"]
    assert _agent_failure_code({"status": "error", "error": message}) == code
    assert _agent_failure_code({"status": "error", "error": message + " more"}) == "agent_failed"
    assert _agent_failure_code({"status": "error", "agent_failure_code": "untrusted"}) == "agent_failed"


def test_throttle_stops_new_admission_but_preserves_replay_and_bound_retry(client, monkeypatch):
    http, states = client
    catalog = "/api/chat/agent-execution-options"
    options = http.get(catalog).json()
    selected = options["default"]
    model = selected["model_id"]
    assert next(m["free"] for m in options["models"] if m["id"] == model)
    url = "/api/chat/sessions/old/messages/stream"
    retry = "/api/chat/sessions/old/messages/retry/stream"
    payload = {"text": "Check the local index", "execution": selected}
    headers = {"Idempotency-Key": "first-request"}
    assert http.post(url, json=payload, headers=headers).status_code == 200
    binding = states["old"]["agent_execution"]
    assert http.get("/api/quota").json()["used"] == 1
    clock = [10_000.]
    monkeypatch.setattr(agent_execution, "_clock", lambda: clock[0])
    agent_execution.note_rate_limit(binding)
    limited = http.get(catalog).json()
    unavailable = [row for row in limited["combinations"] if row["model_id"] == model]
    assert len(unavailable) == 4
    assert all(not c["ready"] and c["retry_after"] == 60
               and "upstream_rate_limited" in c["reasons"] for c in unavailable)
    assert not next(m["ready"] for m in limited["models"] if m["id"] == model)
    assert limited["default"]["model_id"] != model
    assert next(m["free"] and m["ready"] for m in limited["models"]
                if m["id"] == limited["default"]["model_id"])
    assert http.post(url, json=payload, headers=headers).status_code == 200
    assert http.post(retry).status_code == 429
    clock[0] += 1.5
    second = "/api/chat/sessions/second/messages/stream"
    blocked = http.post(second, json=payload)
    assert blocked.status_code == 429
    assert blocked.headers["retry-after"] == "59"
    assert blocked.json()["detail"]["code"] == "AGENT_MODEL_RATE_LIMIT"
    assert "agent_execution" not in states["second"]
    assert http.get("/api/quota").json()["used"] == 1
    assert http.post(second, json={**payload, "execution": limited["default"]}).status_code == 200
    assert http.post(url, json={**payload, "execution": limited["default"]}).status_code == 409
    clock[0] += 58.5
    assert http.get(catalog).json()["default"] == selected
    assert http.post(retry).status_code == 200
    assert states["old"]["agent_execution"] == binding
    assert http.get("/api/quota").json()["used"] == 2


def test_cooldown_is_online_only_and_all_models_may_be_limited(client, monkeypatch):
    http, _ = client
    url = "/api/chat/agent-execution-options"
    opts = http.get(url).json()
    for model in opts["models"]:
        if model["ready"]:
            assert model["free"]
            selected = {**opts["default"], "model_id": model["id"]}
            binding, _ = agent_execution.admit({}, selected)
            agent_execution.note_rate_limit(binding)
    assert not any(pair["ready"] for pair in http.get(url).json()["combinations"])
    assert http.get("/api/quota").json()["used"] == 0
    monkeypatch.setenv("WEBUI_V2_MODE", "local")
    assert agent_execution.active_rate_limits() == {}
    assert any(c["ready"] for c in http.get(url).json()["combinations"])
