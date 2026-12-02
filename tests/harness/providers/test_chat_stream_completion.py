"""Provider cutoff and choice completeness at the real localhost relay boundary."""
import json

import httpx
import pytest

from agent.harness.events import audit_requests
from agent.harness.gateway import EvidenceGateway
from agent.rsi.engine.model_gateway import GatewayPolicy


def frame(choices):
    return b"data: " + json.dumps({"model": "fixture", "choices": choices}).encode() + b"\r\n\r\n"


@pytest.mark.asyncio
@pytest.mark.parametrize("case,expected", [("complete", 200), ("partial_choice", 502),
                                             ("eof_after_done_line", 200), ("post_terminal", 502)])
@pytest.mark.parametrize("live", [False, True])
async def test_chat_completion_checks_every_choice_and_terminal_frame(tmp_path, case, expected, live):
    choices = [{"index": i, "delta": {"content": text}} for i, text in enumerate(("first", "second"))]
    finishes = [{"index": i, "delta": {}, "finish_reason": "stop"}
                for i in range(1 if case == "partial_choice" else 2)]
    raw = frame(choices) + frame(finishes) + b"data: [DONE]\r\n"
    if case != "eof_after_done_line":
        raw += b"\r\n"
    if case == "post_terminal":
        raw += frame([{"index": 0, "delta": {"content": "late"}, "finish_reason": "stop"}])

    seen = []
    async def observe(call, text):
        seen.append(text)
    async def upstream(request):
        return httpx.Response(200, content=raw)

    log = tmp_path / "requests.jsonl"
    config = GatewayPolicy(model="fixture", mode="science_agent", scientific_tools=set())
    async with EvidenceGateway(policy=config, upstream_url="https://fixture.invalid/v1",
            api_key="fixture", output=log, transport=httpx.MockTransport(upstream),
            on_text=observe if live else None) as gateway:
        async with httpx.AsyncClient(trust_env=False) as client:
            response = await client.post(gateway.base_url + "/chat/completions",
                    json={"model": "fixture", "messages": [], "stream": True},
                    headers={"Authorization": "Bearer " + gateway.token})
    assert response.status_code == expected
    if live:
        assert seen == ["first"]
    assert audit_requests(log)["passed"] is (expected == 200)
    if case == "complete":
        assert 'second' in response.text
