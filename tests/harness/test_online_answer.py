"""Regressions for Web Agent's final, tool-free attempt. No external requests."""
import json
from copy import deepcopy

import httpx
import pytest

from agent.harness.chat_tool_budget import ChatToolBudget
from agent.harness.events import audit_requests
from agent.harness.failure_summary import public_failure
from agent.harness.gateway import EvidenceGateway
from agent.rsi.engine.model_gateway import GatewayPolicy


def transcript(count=12):
    messages = [
        {"role": "system", "content": "Keep the user's language."},
        {"role": "user", "content": "How many entries in the index?"},
    ]
    for i in range(count):
        fn = {"name": "mcp__venusfactory__search_tools", "arguments": json.dumps({"query": f"catalog-{i}"})}
        messages.extend([
            {"role": "assistant", "content": None, "reasoning": "private-thought",
             "tool_calls": [{"type": "function", "id": str(i), "function": fn}]},
            {"role": "tool", "tool_call_id": str(i), "content": f"Index entry {i+1}."},
        ])
    return {"model": "fixture", "messages": messages, "tool_choice": "auto",
            "parallel_tool_calls": True, "tools": [{"type": "function", "function": fn_schema()}]}


def fn_schema():
    return {"name": "mcp__venusfactory__search_tools", "parameters": {"type": "object", "properties": {}}}


def completion(kind, streaming):
    message, reason = {"content": ""}, "stop"
    if kind == "success":
        message = {"content": "The index has twelve entries."}
    elif kind == "refusal":
        message = {"refusal": "Declined."}
    elif kind == "thinking":
        message = {"reasoning": "private-thought"}
    elif kind == "filtered":
        reason = "content_filter"
    elif kind == "length":
        reason = "length"
    elif kind == "tool":
        reason = "tool_calls"
        message = {"tool_calls": [{"id": "call_1", "index": 0, "type": "function",
                                   "function": {"name": fn_schema()["name"], "arguments": "{}"}}]}
    elif kind == "incomplete":
        reason = None
    else:
        assert kind == "empty"
    choice = {"index": 0, "finish_reason": reason, "delta" if streaming else "message": message}
    value = json.dumps({"id": "local", "model": "fixture", "choices": [choice],
                       "usage": {"prompt_tokens": 4132, "completion_tokens": 55, "total_tokens": 4187}}).encode()
    return b"data: " + value + b"\n\ndata: [DONE]\n\n" if streaming else value


def online(limit=12):
    budget = ChatToolBudget(limit)
    budget.recover_empty = True
    return budget


def test_replay_ends_the_tool_protocol_without_replaying_arguments_or_hidden_text():
    budget = online()
    budget.used = 12
    source = transcript()
    original = deepcopy(source)
    sent, meta = budget.prepare(source)
    assert source == original and meta["answer_only"] and not sent.get("tools")
    assert "tool_choice" not in sent and "parallel_tool_calls" not in sent
    assert all(m["role"] != "tool" and "tool_calls" not in m for m in sent["messages"])
    encoded = json.dumps(sent)
    for i in range(1, 13):
        assert f"Index entry {i}." in encoded
    assert "Keep the user's language." in encoded and "How many entries" in encoded
    assert "private-thought" not in encoded and "catalog-11" not in encoded
    assert "Index entry" not in sent["messages"][0]["content"]


def test_discovery_loop_guard_only_applies_to_identical_read_only_lookups_of_current_turn():
    budget = online()
    source = transcript(3)
    assert not budget.prepare(source)[1]["answer_only"]
    for item in source["messages"]:
        if item.get("tool_calls"):
            item["tool_calls"][0]["function"]["arguments"] = '{"query":"index"}'
    assert budget.prepare(source)[1]["answer_only"]
    assert not ChatToolBudget(12).prepare(source)[1]["answer_only"]
    source["messages"].append({"role": "user", "content": "New request"})
    assert not budget.prepare(source)[1]["answer_only"]


async def relay(tmp_path, kinds, *, cap=24, stream=True, preview=False, repair=True, exhausted=True, repeat=1):
    calls, text, status = [], [], []
    requests = tmp_path / "usage.jsonl"
    body = {**transcript(12 if exhausted else 0), "stream": stream}

    async def upstream(req):
        payload = json.loads(req.content)
        calls.append(payload)
        k = kinds[min(len(calls), len(kinds)) - 1]
        if k == "rate":
            return httpx.Response(429, json={"error": "rate limit"})
        return httpx.Response(200, content=completion(k, payload.get("stream")))

    async def observe(_, delta):
        text.append(delta)

    policy = GatewayPolicy(model="fixture", mode="science_agent", scientific_tools={"search_tools"}, max_calls=cap)
    async with EvidenceGateway(policy=policy, upstream_url="https://fixture.invalid/v1",
                               api_key="test", output=requests, transport=httpx.MockTransport(upstream),
                               on_text=observe if preview else None, tool_budget=12) as gw:
        gw.chat_tool_budget.recover_empty = repair
        gw.chat_tool_budget.used = 12 if exhausted else 0
        async with httpx.AsyncClient(trust_env=False) as client:
            for _ in range(repeat):
                r = await client.post(gw.base_url + "/chat/completions", json=body,
                                      headers={"Authorization": "Bearer " + gw.token})
                status.append(r.status_code)
        assert len(calls) == gw.calls
    return calls, status, requests, text


@pytest.mark.asyncio
@pytest.mark.parametrize("stream,preview", [(True, True), (False, True), (False, False), (True, False)])
@pytest.mark.parametrize("exhausted", [False, True])
async def test_one_changed_attempt_keeps_costs_and_returns_public_text(tmp_path, stream, preview, exhausted):
    calls, statuses, log, text = await relay(tmp_path, ["empty", "success"], stream=stream,
                                            preview=preview, exhausted=exhausted)
    assert statuses == [200] and len(calls) == 2 and calls[0] != calls[1]
    assert not calls[1].get("tools") and bool(calls[0].get("tools")) is (not exhausted)
    assert all(c["model"] == "fixture" for c in calls)
    assert not preview or "".join(text) == "The index has twelve entries."
    events = [json.loads(line) for line in log.read_text().splitlines()]
    sent = [e for e in events if e["event"] == "request"]
    assert len({row["request_sha256"] for row in sent}) == 2
    assert sent[1]["answer_only"] and sent[1]["chat_repair_of"] == sent[0]["call"]
    audit = audit_requests(log)
    assert audit["passed"] and audit["model_calls"] == 2
    assert sum(u["total_tokens"] for u in audit["usage"]) == 8374
    for value in ("private-thought", "How many entries", "The index has twelve", "Index entry", "catalog-11"):
        assert value not in log.read_text()


@pytest.mark.asyncio
@pytest.mark.parametrize("cap,expected", [(1, 1), (2, 2), (24, 2)])
async def test_terminal_empty_cannot_repeat_six_times_or_escape_the_cap(tmp_path, cap, expected):
    calls, statuses, log, text = await relay(tmp_path, ["empty"], cap=cap, repeat=6, preview=True)
    assert len(calls) == expected and not any(s == 200 for s in statuses)
    assert not text and public_failure(log)["code"] == "model_response_empty"
    assert not audit_requests(log)["passed"]


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["success", "refusal", "filtered", "rate", "length", "incomplete", "tool", "thinking"])
async def test_never_repair_unrelated_completions(tmp_path, kind):
    calls, _, _, _ = await relay(tmp_path, [kind], exhausted=False)
    assert len(calls) == 1


@pytest.mark.asyncio
async def test_no_change_to_noninteractive_transport(tmp_path):
    calls, statuses, _, _ = await relay(tmp_path, ["empty"], repair=False)
    assert statuses == [200] and len(calls) == 1
    assert calls[0]["messages"][-1]["role"] == "tool"
