"""Multiline SSE fixtures for validation, metering and tool dispatch."""
import json

import httpx
import pytest

from agent.harness.chat_tool_budget import ChatToolBudget
from agent.harness.empty_response_recovery import response_shape
from agent.harness.gateway import inspect_response
from agent.harness.provider_response_diagnostics import response_evidence
from agent.harness.provider_usage import reported_usage
from agent.harness.role_stream import read_role_stream
from agent.harness.sse_frames import data_events
from agent.harness.tool_response_names import normalize, PREFIX
from agent.rsi.engine.openrouter_policy import verify_free_response, verify_free_responses_response


def event(value, *, eol=b"\r\n"):
    lines = [b"data: " + line for line in json.dumps(value, indent=1).encode().splitlines()]
    return eol.join([b"id: 91", *lines[:1], b": keepalive", *lines[1:], b"", b""])


def choice(index, finish, **delta):
    return {"index": index, "finish_reason": finish, "delta": delta}


def test_tool_aliases_and_limits_apply_across_multiline_events():
    tools = [{"function": {"name": PREFIX + "search_tools"}}]
    calls = [{"index": i, "id": f"call{i}", "function": {"name": "search_", "arguments": "{"}} for i in (0, 1)]
    tails = [{"index": i, "function": {"name": "tools", "arguments": "}"}} for i in (0, 1)]
    stream = (event({"choices": [choice(0, None, tool_calls=calls)]})
              + event({"choices": [choice(0, "tool_calls", tool_calls=tails)]}) + b"data: [DONE]\r\n\r\n")
    canonical, aliases = normalize(stream, True, tools)
    delivered, budget = ChatToolBudget(1).deliver(canonical, True)
    assert len(aliases) == 2
    assert budget == {"admitted": 1, "not_dispatched": 1, "used": 1}
    assert delivered.count(b"id: 91") == delivered.count(b": keepalive") == 2
    first, last, marker = data_events(delivered)
    assert marker == b"[DONE]"
    calls = [json.loads(data)["choices"][0]["delta"]["tool_calls"] for data in (first, last)]
    assert all([call["index"] for call in row] == [0] for row in calls)
    assert calls[0][0]["function"]["name"] == PREFIX + "search_tools"
    assert "".join(row[0]["function"]["arguments"] for row in calls) == "{}"


@pytest.mark.parametrize("eol", [b"\n", b"\r\n", b"\r"])
@pytest.mark.asyncio
async def test_multiline_evidence_role_and_compatible_chat_eof(eol):
    usage = {"prompt_tokens": 5, "completion_tokens": 2, "total_tokens": 7, "cost": 0}
    stream = event({"model": "fixture", "choices": [choice(0, "stop", content="text")], "usage": usage}, eol=eol)
    stream += b"data: [DONE]"  # Several Chat providers close at this line.
    assert inspect_response(stream, True) == usage
    assert reported_usage(stream, True) == {"input_tokens": 5, "output_tokens": 2, "total_tokens": 7}
    evidence = response_evidence(stream, True)
    assert evidence["done"] and evidence["usage_present"] and not evidence["malformed"]
    assert response_shape(stream, True)["recognized"]
    assert verify_free_response(stream, True, "fixture:free")["billed_cost"] == 0
    role = await read_role_stream(httpx.Response(200, content=stream))
    assert role["choices"][0]["message"]["content"] == "text"


def test_multiple_choices_and_post_terminal_frames_remain_validated():
    stream = event({"choices": [choice(0, "stop", content="one"), choice(1, None, content="two")]})
    end = b"data: [DONE]\n\n"
    with pytest.raises(ValueError, match="Incomplete"):
        inspect_response(stream + end, True)
    complete = stream + event({"choices": [choice(1, "stop")]}) + end
    inspect_response(complete, True)
    with pytest.raises(ValueError, match="after chat terminator"):
        inspect_response(complete + event({"choices": []}), True)


@pytest.mark.parametrize("cost,allowed", [(0, True), (1, False), (None, False)])
def test_openrouter_response_cost_and_measured_usage(cost, allowed):
    usage = {"input_tokens": 8, "output_tokens": 2, "cost": cost}
    completed = {"status": "completed", "model": "fixture", "usage": usage}
    raw = event({"type": "response.completed", "response": completed})
    assert reported_usage(raw, True, responses=True) == {"input_tokens": 8, "output_tokens": 2}
    if allowed:
        assert verify_free_responses_response(raw, True, "fixture:free")["billed_cost"] == 0
    else:
        with pytest.raises(ValueError, match="zero billed cost"):
            verify_free_responses_response(raw, True, "fixture:free")
