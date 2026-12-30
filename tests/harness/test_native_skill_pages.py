"""Native Web Agent checks over a loopback model and the actual skill index.

Set VENUS_TEST_NATIVE_SKILLS=1 with managed runtimes and the scientific skill
submodule installed. Set VENUS_TEST_FREE_PROFILES=1 for each enabled free model
route, or use -k to run a subset. All model responses and token counts use
loopback fixtures. Only VENUS_TEST_PUBLIC_CITATION=1 enables a public Europe
PMC metadata lookup. That test requires the local scheduler dependencies.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import socket
import sqlite3
import uuid
from contextlib import closing
from dataclasses import replace
from pathlib import Path

import httpx
import pytest
from aiohttp import web
from fastapi import FastAPI

from agent import skills
from agent.harness.catalog import ExecutionCatalog
from agent.harness.contracts import Budget, ModelBinding, Profile
from agent.rsi import live_model_gateway
from agent.session_store import SessionStore, SqliteBackend
from backend.web_v2 import agent_execution
from backend.web_v2.chat_api import _shared, _stream_agent, messages, sessions
from backend.web_v2.online_access import VisitorMiddleware

pytestmark = pytest.mark.skipif(
    os.getenv("VENUS_TEST_NATIVE_SKILLS") != "1", reason="Native Web Agent clients are opt-in",
)
NATIVE = ("deepseek-harness", "codex", "kimi-code", "claude-code")


def _values(item):
    """Read structured results from the SDK's JSON or text envelopes."""
    if isinstance(item, dict):
        yield item
        for val in item.values():
            yield from _values(val)
    elif isinstance(item, list):
        for val in item:
            yield from _values(val)
    elif isinstance(item, str) and len(item) < 50000:
        try:
            val = json.loads(item)
        except ValueError:
            # Some SDKs attach a plain-text header to MCP text results.
            left = item.find("{")
            if left < 0 or not item[:left].strip().endswith("Output:"):
                return
            try:
                val, end = json.JSONDecoder().raw_decode(item, left)
            except ValueError:
                return
            if item[end:].strip():
                return
        if isinstance(val, (dict, list, str)):
            yield from _values(val)


def _reply(body, step, operation, arguments):
    identity = "lookup-" + str(step)
    if operation is None:
        message = {"role": "assistant", "content": arguments}
        finish = "stop"
    else:
        names = [x["function"]["name"] for x in body["tools"]]
        choices = [name for name in names if name == operation or name.endswith("__" + operation)]
        assert len(choices) == 1
        message = {"role": "assistant", "content": None, "tool_calls": [
            {"id": identity, "type": "function",
             "function": {"name": choices[0], "arguments": json.dumps(arguments)}}]}
        finish = "tool_calls"
    common = {"id": identity, "created": 1, "model": body["model"]}
    usage = {"prompt_tokens": 10, "completion_tokens": 3, "total_tokens": 13}
    if not body.get("stream"):
        return web.json_response({**common, "object": "chat.completion", "usage": usage,
                                 "choices": [{"index": 0, "message": message, "finish_reason": finish}]})
    delta = message.copy()
    if operation is not None:
        delta.pop("content", None)
        delta["tool_calls"] = [{"index": 0, **item} for item in message["tool_calls"]]
    chunks = [
        {**common, "object": "chat.completion.chunk",
         "choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
        {**common, "object": "chat.completion.chunk", "usage": usage,
         "choices": [{"index": 0, "delta": {}, "finish_reason": finish}]},
    ]
    text = "".join("data: " + json.dumps(c) + "\n\n" for c in chunks) + "data: [DONE]\n\n"
    return web.Response(text=text, content_type="text/event-stream")


def _response_tools(body):
    for block in body["tools"]:
        if block["type"] == "function":
            yield block, None
        elif block["type"] == "namespace":
            assert block["name"] == "mcp__venusfactory"
            for child in block["tools"]:
                assert child["type"] == "function"
                yield child, block["name"]


def _response_api(body, step, operation, arguments):
    from agent.harness.responses_bridge import response_sse
    identity = f"fixture_{step}"
    call = operation is not None
    if call:
        choices = [(t["name"], namespace) for t, namespace in _response_tools(body) if
                   t.get("name") == operation or t.get("name", "").endswith("__" + operation)]
        assert len(choices) == 1
        item = dict(id="fc_" + identity, type="function_call", call_id="call_" + identity,
                    name=choices[0][0], arguments=json.dumps(arguments), status="completed")
        if choices[0][1]:
            item["namespace"] = choices[0][1]
    else:
        item = dict(id="msg_" + identity, type="message", role="assistant", status="completed",
                    content=[dict(type="output_text", text=arguments, annotations=[])])
    answer = dict(id="resp_" + identity, object="response", model=body["model"], status="completed",
                  output=[item], usage=dict(input_tokens=10, output_tokens=3, total_tokens=13))
    if not body.get("stream"):
        return web.json_response(answer)
    return web.Response(body=response_sse(answer), content_type="text/event-stream")


def _normalized(body):
    return {"tools": [{"function": t} for t, _ in _response_tools(body)],
            "messages": [{"role": "tool", "content": x["output"]} for x in body["input"]
                         if x.get("type") == "function_call_output"]}


def _profiles():
    if os.getenv("VENUS_TEST_FREE_PROFILES") != "1":
        return [None]
    path = Path(__file__).resolve().parents[2] / "configs/harness/free_execution_catalog.json"
    rows = json.loads(path.read_text(encoding="utf-8"))["models"]
    enabled = [(row["id"], row["binding"]["model"]) for row in rows if row["enabled"]]
    assert enabled
    return [pytest.param(pair, id=pair[0]) for pair in enabled]


def _bind_loopback(tmp_path, harness, endpoint, free_profile):
    """Choose a real free profile when requested. No request can use the public endpoint."""
    if free_profile is None:
        profile = Profile(
            mode="science_agent", harness=harness,
            model=ModelBinding(provider="test", model="test-glm", base_url=endpoint,
                               credential_env="TEST_INDEX_KEY"),
            budget=Budget(wall_seconds=145, request_seconds=28, model_calls=11, tool_calls=11,
                          output_tokens=4096, thinking="disabled"),
        )
        selection = {"harness": harness, "model_id": "profile-default"}
        return ExecutionCatalog(tmp_path, profile), profile, selection

    model_id, expected = free_profile
    registered = agent_execution.catalog()
    selection = {"harness": harness, "model_id": model_id}
    chosen, selected = registered.select(selection)
    assert selected.id == model_id and agent_execution.free_model(chosen.model)
    assert chosen.model.model == expected
    assert chosen.model.protocol == ("responses" if harness == "codex" else "chat_completions")
    local = replace(chosen.model, base_url=endpoint, credential_env="TEST_INDEX_KEY")
    profile = replace(chosen, model=local, budget=replace(chosen.budget, wall_seconds=145,
                      request_seconds=28, model_calls=11, tool_calls=11))
    assert profile.budget.output_tokens == 4096

    def select(request):
        assert request == selection
        return profile, replace(selected, binding=local, credential_toml=None)
    registered.select = select
    return registered, profile, selection


class DirectoryTurn:
    query = "文献检索"
    expected_guide = None
    prompt = "Find local guides and check their pagination."
    requests = 9
    tools = ["search_research_tools"]

    def __init__(self):
        self.steps = 0
        self.total = None
        self.first = None
        self.page = None
        self.reply = None
        self.failures = []

    def decide(self, body, number):
        names = [t["function"]["name"].split("__")[-1] for t in body["tools"]]
        assert {"search_tools", "describe_tool", "call_tool"} <= set(names)
        assert "list_skills" not in names and "read_skill" not in names
        if number == 1:
            return "search_tools", {"category": "guides", "query": "skill", "limit": 8}
        tools = [v for v in body["messages"] if v.get("role") == "tool"]
        assert tools
        feedback = tools[-1]["content"]
        rows = list(_values(feedback))
        if number == 8:
            assert any({"query", "kind"} <= set(item.get("properties", {})) for item in rows)
            return "call_tool", {"name": "search_research_tools", "arguments": {
                "kind": "tools", "query": "unzip_archive"}}
        if number == 9:
            item, = [item for item in rows if "matching_tools" in item]
            assert item["success"] and item["available_tools"] > 0
            assert item["matching_tools"] == 0 and item["results"] == []
            return None, self.reply
        if number == 2:
            names = [x["name"] for r in rows for x in r.get("tools", [])]
            assert "list_skills" in names and "read_skill" in names
            return "describe_tool", {"name": "list_skills"}
        if number == 3:
            assert any("query" in item.get("properties", {}) for item in rows)
            return "call_tool", {"name": "list_skills", "arguments": {"query": self.query, "limit": 1}}
        if number == 4:
            page, = [item for item in rows if "items" in item and item.get("success") is True]
            assert len(page["items"]) == 1 and page["total"] > 0
            expected = skills.build_list_skills_response(self.query, limit=1)
            assert (page["total"], page["items"]) == (expected["total"], expected["items"])
            assert "content" not in page["items"][0]
            self.total = page["total"]
            self.first = page["items"][0]["skill_id"]
            assert page["available_ids"] == [self.first]
            if self.expected_guide is not None:
                assert self.first == self.expected_guide
            return "describe_tool", {"name": "read_skill"}
        if number == 5:
            assert any({"skill_id", "offset", "version"} <= set(item.get("properties", {})) for item in rows)
            return "call_tool", {"name": "read_skill", "arguments": {"skill_id": self.first, "limit": 80}}
        page, = [item for item in rows if item.get("skill_id") == self.first and "next_offset" in item]
        assert page["success"] and len(page["content"]) == 80
        if number == 6:
            assert page["offset"] == 0 and page["next_offset"] == 80
            self.page = page
            return "call_tool", {"name": "read_skill", "arguments": {
                "skill_id": self.first, "limit": 80, "version": page["version"], "offset": page["next_offset"]}}
        assert number == 7
        assert page["offset"] == 80 and page["next_offset"] == 160
        assert page["version"] == self.page["version"]
        assert self.page["content"] + page["content"] == skills.get_skill_content(self.first)[:160]
        self.reply = f"Index verified {self.total} {self.page['next_offset']} {page['next_offset']}"
        return "describe_tool", {"name": "search_research_tools"}

    async def upstream(self, request):
        self.steps += 1
        try:
            body = await request.json()
            assert body["model"] == self.model
            if self.protocol == "responses":
                assert request.path == "/v1/responses"
                return _response_api(body, self.steps, *self.decide(_normalized(body), self.steps))
            assert request.path == "/v1/chat/completions"
            return _reply(body, self.steps, *self.decide(body, self.steps))
        except Exception as exc:
            self.failures.append((self.steps, exc))
            return web.json_response({"error": {"message": "fixture mismatch"}}, status=400)


class CitationTurn(DirectoryTurn):
    """Continue the same first two skill pages into a public metadata query."""

    prompt = "Check local guides and retrieve one Europe PMC citation about interrater reliability."
    requests = 10
    tools = ["search_tools", "query_europepmc"]

    def decide(self, body, number):
        if number <= 7:
            step = super().decide(body, number)
            if number == 7:
                return "search_tools", {"category": "literature", "query": "Europe PMC", "limit": 8}
            return step
        feedback = [m for m in body["messages"] if m.get("role") == "tool"][-1]["content"]
        rows = list(_values(feedback))
        if number == 8:
            assert any(t["name"] == "query_europepmc" for row in rows for t in row.get("tools", []))
            return "describe_tool", {"name": "query_europepmc"}
        if number == 9:
            assert any({"query", "limit"} <= set(row.get("properties", {})) for row in rows)
            return "call_tool", {"name": "query_europepmc", "arguments": {
                "query": "interrater reliability", "limit": 1}}
        assert number == 10
        result = next(row for row in rows if "records" in row and "status" in row)
        assert result["status"] == "completed"
        record, = result["records"]
        assert record["id"] and record["title"].strip() and record["source"]
        assert record["url"] == f"https://europepmc.org/article/{record['source']}/{record['id']}"
        checksum = hashlib.sha256((record["url"] + record["title"]).encode()).hexdigest()
        self.reply += " Citation " + checksum[:20]
        return None, self.reply


def _check_child(db, sid, tmp_path):
    from backend.scheduler import JobQueue

    parent, = db.execute("SELECT DISTINCT run_id FROM usage_events WHERE name != 'query_europepmc'")
    child, = db.execute("SELECT run_id FROM usage_events WHERE name = 'query_europepmc' AND kind='tool'")
    queue = JobQueue()
    assert queue.root == tmp_path / "chat-queue"
    chat, tool = queue.get(parent[0]), queue.get(child[0])
    assert chat["owner"] == tool["owner"] and chat["owner"]
    assert chat["status"] == tool["status"] == "completed"
    assert tool["metadata"]["parent_job"] == chat["id"]
    assert chat["metadata"]["session_id"] == tool["metadata"]["session_id"] == sid
    assert tool["metadata"]["tool"] == "query_europepmc"


def check_usage(db_path, sid, harness, fixture):
    # The fixture reports exactly 10 input and 3 output tokens per request.
    # Match the SDK-independent usage ledger against complete gateway receipts.
    with closing(sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True)) as db:
        groups = db.execute(
            "SELECT kind, status, count(*), sum(input_tokens), sum(output_tokens), sum(total_tokens) "
            "FROM usage_events WHERE session_id=? AND mode='agent' AND harness=? "
            "GROUP BY kind, status ORDER BY kind, status", (sid, harness),
        ).fetchall()
        n = fixture.requests
        tools = [
            "describe_tool", "describe_tool", "describe_tool", "list_skills",
            "read_skill", "read_skill", "search_tools", *fixture.tools,
        ]
        assert groups == [
            ("model", "completed", n, 10 * n, 3 * n, 13 * n),
            ("tool", "completed", len(tools), None, None, None),
        ]
        child = "query_europepmc" in tools
        assert db.execute("SELECT count(*), count(DISTINCT run_id) FROM usage_events").fetchone() == (
            n + len(tools), 2 if child else 1,
        )
        names = db.execute("SELECT name FROM usage_events WHERE kind='tool' ORDER BY name").fetchall()
        assert [name for name, in names] == sorted(tools)
        if child:
            _check_child(db, sid, db_path.parent)


@pytest.fixture
def native_chat_driver(tmp_path, monkeypatch):
    """Run the real worker against this test's private queue and in-memory app.

    The shared HTTP fixture exercises a synthetic stream. This integration
    test must go through the real worker, including its terminal event filter
    and the owner inherited by child jobs.
    """
    from backend.web_v2 import chat_runs
    from backend.web_v2.chat_api import _hooks_runtime

    monkeypatch.setenv("VENUS_JOB_QUEUE_ROOT", str(tmp_path / "chat-queue"))
    monkeypatch.setenv("VENUS_WORKER_AUTOSTART", "0")
    original = chat_runs.response
    active = {}

    async def run(queue, identity, owner, sid):
        row = queue.get(identity)
        assert row["owner"] == owner
        claim = queue.claim_next(row["namespace"], "api")
        assert claim and claim["id"] == identity
        lease = claim["lease"]

        async def renew():
            while True:
                queue.heartbeat(identity, lease)
                await asyncio.sleep(0.2)

        task = asyncio.create_task(renew())
        status = "failed"
        try:
            with monkeypatch.context() as env:
                env.setenv("VENUS_QUEUE_JOB_ID", identity)
                env.setenv("VENUS_QUEUE_LEASE_TOKEN", lease)
                env.setenv("VENUS_QUEUE_OWNER", owner)
                if await chat_runs.worker(sid) == 0:
                    status = "completed"
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            queue.finish(identity, status, lease=lease)

    def response(queue, identity, owner, sid, cursor=""):
        if identity not in active:
            active[identity] = asyncio.create_task(run(queue, identity, owner, sid))
        return original(queue, identity, owner, sid, cursor)

    def install(store):
        monkeypatch.setattr(_hooks_runtime, "_session_store", store)
        monkeypatch.setattr(chat_runs, "response", response)
    return install


@pytest.mark.parametrize("free_profile", _profiles())
@pytest.mark.parametrize("harness", NATIVE)
def test_native_directory_round_trip(tmp_path, monkeypatch, native_chat_driver, harness, free_profile):
    """Exercise the SDK subprocess, HTTP routes, queue, persistence and visitor isolation."""
    _run_turn(tmp_path, monkeypatch, native_chat_driver, harness, free_profile, DirectoryTurn())


@pytest.mark.parametrize("query,expected", [
    ("As a reviewer, how should I assess this manuscript?", "peer-review"),
    ("帮我把这份论文的参考文献整理成 BibTeX。", "citation-management"),
], ids=("peer-review", "references-zh"))
@pytest.mark.parametrize("free_profile", _profiles())
@pytest.mark.parametrize("harness", NATIVE)
def test_native_guide_request(tmp_path, monkeypatch, native_chat_driver, harness, free_profile,
                              query, expected):
    """Find an installed guide by task, then read two pages through the native client."""
    fixture = DirectoryTurn()
    fixture.prompt = fixture.query = query
    fixture.expected_guide = expected
    _run_turn(tmp_path, monkeypatch, native_chat_driver, harness, free_profile, fixture)


@pytest.mark.skipif(os.getenv("VENUS_TEST_PUBLIC_CITATION") != "1",
                    reason="A real Europe PMC metadata lookup requires explicit opt-in")
@pytest.mark.parametrize("harness", NATIVE)
def test_native_citation_round_trip(tmp_path, monkeypatch, native_chat_driver, harness):
    """Attach an isolated scheduler and check the chat-to-tool owner and usage chain."""
    from backend.scheduler import JobQueue, process_token, stop_process_tree
    from mcp_tools.scheduler import service

    assert JobQueue().root == tmp_path / "chat-queue"
    monkeypatch.setenv("WEBUI_V2_MODE", "online")
    monkeypatch.setenv("VENUS_RUNTIME_ROOT", str(tmp_path / "runtime"))
    monkeypatch.setenv("VENUS_ACCESS_DB", str(tmp_path / "access.db"))
    monkeypatch.setenv("VENUS_USAGE_DB", str(tmp_path / "usage.db"))
    monkeypatch.setenv("TEMP_OUTPUTS_DIR", str(tmp_path / "outputs"))
    assert service.control_dir().resolve().is_relative_to(tmp_path)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(128)
        monkeypatch.setenv("MCP_HTTP_PORT", str(listener.getsockname()[1]))
        state = service.ensure_service(listener=listener, scheduler_only=True, env_overrides={
            "VENUS_WORKER_AUTOSTART": "1", "VENUS_WORKER_IDLE_TIMEOUT": "1",
            "VENUS_WORKERS_CPU": "1", "VENUS_WORKERS_API": "1", "VENUS_WORKERS_GPU": "1",
        })
    path = service.control_dir() / "process.json"
    assert path.resolve() == path and path.is_relative_to(tmp_path)
    own = json.loads(path.read_bytes())
    assert own["pid"] == state["pid"] and own["token"] == process_token(own["pid"])
    try:
        _run_turn(tmp_path, monkeypatch, native_chat_driver, harness, None, CitationTurn())
    finally:
        stop_process_tree(own["pid"], own["token"])
        assert process_token(own["pid"]) != own["token"]


def _run_turn(tmp_path, monkeypatch, native_chat_driver, harness, free_profile, fixture):
    async def exercise():
        server = web.Application()
        server.router.add_post("/v1/chat/completions", fixture.upstream)
        server.router.add_post("/v1/responses", fixture.upstream)
        runner = web.AppRunner(server)
        await runner.setup()
        try:
            site = web.TCPSite(runner, "127.0.0.1", 0)
            await site.start()
            port = site._server.sockets[0].getsockname()[1]
            endpoint = f"http://127.0.0.1:{port}/v1"
            monkeypatch.setenv("WEBUI_V2_MODE", "online")
            monkeypatch.setenv("VENUS_RUNTIME_ROOT", str(tmp_path / "runtime"))
            catalog, profile, selection = _bind_loopback(tmp_path, harness, endpoint, free_profile)
            fixture.model = profile.model.model
            fixture.protocol = profile.model.protocol

            def authorize_loopback(**binding):
                assert binding == {"model": fixture.model, "base_url": endpoint, "protocol": fixture.protocol,
                                   "output_tokens": 4096}
                return {"policy_id": "loopback-test", "scope": "offline_integration"}

            monkeypatch.setattr(live_model_gateway, "authorize_model", authorize_loopback)
            monkeypatch.setenv("TEST_INDEX_KEY", "unit-test-key")
            monkeypatch.setenv("WEBUI_V2_ONLINE_DAILY_CHAT_LIMIT", "3")
            monkeypatch.setenv("VENUS_ACCESS_DB", str(tmp_path / "access.db"))
            monkeypatch.setenv("VENUS_USAGE_DB", str(tmp_path / "usage.db"))
            monkeypatch.setattr(agent_execution, "catalog", lambda: catalog)
            monkeypatch.setattr(agent_execution, "free_model", lambda binding: binding == profile.model)
            root = tmp_path / "evidence"
            monkeypatch.setattr(_stream_agent, "EVIDENCE_ROOT", root)
            store = SessionStore(
                backend=SqliteBackend(str(tmp_path / "sessions.db")), ensure_runtime_fn=lambda state: state,
            )
            native_chat_driver(store)
            for module in (sessions, _shared, _stream_agent):
                monkeypatch.setattr(module, "_session_store", store)
            sid = uuid.uuid4().hex
            monkeypatch.setattr(sessions, "initialize_session_state", lambda: {
                "session_id": sid, "created_at": "test", "history": [],
                "agent_session_dir": str(tmp_path / "workspace"),
            })
            app = FastAPI()
            app.add_middleware(VisitorMiddleware)
            app.include_router(messages.router, prefix="/api/chat")
            app.include_router(sessions.router, prefix="/api/chat")
            url = f"/api/chat/sessions/{sid}"
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://test") as client:
                started = await client.post("/api/chat/sessions", json={"chat_mode": "science_agent"})
                assert started.status_code == 200 and started.json()["session_id"] == sid
                response = await client.post(url + "/messages/stream", json={
                    "text": fixture.prompt, "chat_mode": "science_agent",
                    "execution": selection,
                })
                assert response.status_code == 200
                assert not fixture.failures
                assert response.text.splitlines().count("event: done") == 1
                assert fixture.steps == fixture.requests and fixture.reply in response.text
                store._mem.clear()
                restored = (await client.get(url)).json()
                assert restored["status"] == "completed" and not restored["agent_failure_code"]
                assert [row["role"] for row in restored["history"]].count("user") == 1
                assert fixture.reply in json.dumps(restored["history"])
                requests, = root.glob("*/*/model_requests.jsonl")
                evidence = json.loads((requests.parent / "run.json").read_text())
                assert evidence["status"] == "completed"
                assert evidence["requests"]["passed"] and evidence["events"]["passed"]
                assert evidence["events"]["tool_errors"] == 0
                received = [record for record in map(json.loads, requests.read_text().splitlines())
                            if record["event"] == "response"]
                assert len(received) == fixture.requests and all(r.get("completed") is True for r in received)
                check_usage(tmp_path / "usage.db", sid, harness, fixture)
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://test") as other:
                    assert (await other.get(url)).status_code in (403, 404)
        finally:
            await runner.cleanup()

    asyncio.run(exercise())
