"""Native Web Agent checks over a loopback model and the actual skill index.

Set VENUS_TEST_NATIVE_SKILLS=1 with managed runtimes and the scientific skill
submodule installed. Use -k to run only a selected native client. Model messages
and token counts are generated here. No provider key or internet access is needed.
"""
from __future__ import annotations

import asyncio
import json
import os
import sqlite3
import uuid
from contextlib import closing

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


class DirectoryTurn:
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
        if number == 2:
            names = [x["name"] for r in rows for x in r.get("tools", [])]
            assert "list_skills" in names and "read_skill" in names
            return "describe_tool", {"name": "list_skills"}
        if number == 3:
            assert any("query" in item.get("properties", {}) for item in rows)
            return "call_tool", {"name": "list_skills", "arguments": {"query": "文献检索", "limit": 1}}
        if number == 4:
            page, = [item for item in rows if "items" in item and item.get("success") is True]
            assert len(page["items"]) == 1 and page["total"] > 0
            expected = skills.build_list_skills_response("文献检索", limit=1)
            assert (page["total"], page["items"]) == (expected["total"], expected["items"])
            assert "content" not in page["items"][0]
            self.total = page["total"]
            self.first = page["items"][0]["skill_id"]
            assert page["available_ids"] == [self.first]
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
        return None, self.reply

    async def upstream(self, request):
        self.steps += 1
        try:
            body = await request.json()
            assert body["model"] == "test-glm"
            return _reply(body, self.steps, *self.decide(body, self.steps))
        except Exception as exc:
            self.failures.append((self.steps, exc))
            return web.json_response({"error": {"message": "fixture mismatch"}}, status=400)


def check_usage(db_path, sid, harness):
    # The fixture reports exactly 10 input and 3 output tokens per request.
    # Match the SDK-independent usage ledger against complete gateway receipts.
    with closing(sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True)) as db:
        groups = db.execute(
            "SELECT kind, status, count(*), sum(input_tokens), sum(output_tokens), sum(total_tokens) "
            "FROM usage_events WHERE session_id=? AND mode='agent' AND harness=? "
            "GROUP BY kind, status ORDER BY kind, status", (sid, harness),
        ).fetchall()
        assert groups == [("model", "completed", 7, 70, 21, 91), ("tool", "completed", 6, None, None, None)]
        assert db.execute("SELECT count(*), count(DISTINCT run_id) FROM usage_events").fetchone() == (13, 1)
        tools = db.execute("SELECT name FROM usage_events WHERE kind='tool' ORDER BY name").fetchall()
        assert [name for name, in tools] == [
            "describe_tool", "describe_tool", "list_skills", "read_skill", "read_skill", "search_tools",
        ]


@pytest.mark.parametrize("harness", NATIVE)
def test_native_directory_round_trip(tmp_path, monkeypatch, durable_chat_driver, harness):
    """Exercise the SDK subprocess, HTTP routes, queue, persistence and visitor isolation."""
    async def exercise():
        fixture = DirectoryTurn()
        server = web.Application()
        server.router.add_post("/v1/chat/completions", fixture.upstream)
        runner = web.AppRunner(server)
        await runner.setup()
        try:
            site = web.TCPSite(runner, "127.0.0.1", 0)
            await site.start()
            port = site._server.sockets[0].getsockname()[1]
            endpoint = f"http://127.0.0.1:{port}/v1"
            profile = Profile(
                mode="science_agent", harness=harness,
                model=ModelBinding(
                    provider="test", model="test-glm", base_url=endpoint, credential_env="TEST_INDEX_KEY",
                ),
                budget=Budget(wall_seconds=145, request_seconds=28, model_calls=9, tool_calls=9,
                              output_tokens=4096, thinking="disabled"),
            )

            def authorize_loopback(**binding):
                assert binding == {"model": "test-glm", "base_url": endpoint, "protocol": "chat_completions",
                                   "output_tokens": 4096}
                return {"policy_id": "loopback-test", "scope": "offline_integration"}

            monkeypatch.setattr(live_model_gateway, "authorize_model", authorize_loopback)
            monkeypatch.setenv("TEST_INDEX_KEY", "unit-test-key")
            monkeypatch.setenv("WEBUI_V2_MODE", "online")
            monkeypatch.setenv("WEBUI_V2_ONLINE_DAILY_CHAT_LIMIT", "3")
            monkeypatch.setenv("VENUS_RUNTIME_ROOT", str(tmp_path / "runtime"))
            monkeypatch.setenv("VENUS_ACCESS_DB", str(tmp_path / "access.db"))
            monkeypatch.setenv("VENUS_USAGE_DB", str(tmp_path / "usage.db"))
            monkeypatch.setattr(agent_execution, "catalog", lambda: ExecutionCatalog(tmp_path, profile))
            monkeypatch.setattr(agent_execution, "free_model", lambda binding: binding.provider == "test")
            root = tmp_path / "evidence"
            monkeypatch.setattr(_stream_agent, "EVIDENCE_ROOT", root)
            store = SessionStore(
                backend=SqliteBackend(str(tmp_path / "sessions.db")), ensure_runtime_fn=lambda state: state,
            )
            durable_chat_driver(store, use_worker=True)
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
            selection = {"harness": harness, "model_id": "profile-default"}
            url = f"/api/chat/sessions/{sid}"
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://test") as client:
                started = await client.post("/api/chat/sessions", json={"chat_mode": "science_agent"})
                assert started.status_code == 200 and started.json()["session_id"] == sid
                response = await client.post(url + "/messages/stream", json={
                    "text": "Find local guides and check their pagination.", "chat_mode": "science_agent",
                    "execution": selection,
                })
                assert response.status_code == 200
                assert not fixture.failures
                assert response.text.splitlines().count("event: done") == 1
                assert fixture.steps == 7 and fixture.reply in response.text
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
                assert len(received) == 7 and all(r.get("completed") is True for r in received)
                check_usage(tmp_path / "usage.db", sid, harness)
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://test") as other:
                    assert (await other.get(url)).status_code in (403, 404)
        finally:
            await runner.cleanup()

    asyncio.run(exercise())
