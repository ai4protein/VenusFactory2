"""Scientist output channels, prompt provenance and role boundaries."""
import hashlib
import json
from types import SimpleNamespace

import httpx
import pytest

from agent.harness import autonomous_research as research
from agent.harness.research_consultation import output_contract, role_instruction, role_payload
from agent.harness.research_verification_contract import VERIFICATION_DESCRIPTION
from agent.harness.scientist_gateway_policy import ScientistGatewayPolicy, ScientistResponsesPolicy
from agent.harness.scientist_role_output import RoleOutputError
from agent.scientist.prompts import VERSION, fingerprint


@pytest.mark.parametrize("objective,kind", [
    ("Build a reusable CSV validator for lab files.", "tool"),
    ("Train a classifier on these measurements.", "model"),
    ("Look at these files.", "unknown"),
])
def test_planning_hint_is_provisional(objective, kind):
    assert research.planning_kind(objective) == kind
    expected = "model" if kind == "model" else "analysis"
    assert research.planning_kind(objective, {"deliverable": "analysis"}) == expected
    assert research.planning_kind(objective, {"deliverable": "model"}) == "model"


def test_prompt_identity_uses_exact_utf8_bytes():
    sample = "Review · 新"
    assert fingerprint(sample) == {"version": VERSION, "bytes": len(sample.encode()),
                                   "sha256": hashlib.sha256(sample.encode()).hexdigest()}
    assert fingerprint(sample) != fingerprint(sample + " ")


@pytest.mark.parametrize("protocol", ["responses", "chat_completions"])
@pytest.mark.parametrize("role", ["PI", "CB", "SC"])
def test_single_authoritative_output_channel(role, protocol):
    context = {"task_kind": "tool", "plan": {"deliverable": "tool", "steps": []}}
    spec = output_contract(role, protocol, context)
    text = role_instruction(role, context, spec, typed=True, unattended=True, task_kind="tool")
    _, body = role_payload("fixture", protocol, text, context, spec)
    assert spec["name"] in text and "Exact response schema" not in text
    assert "response_format" not in body and "text" not in body
    assert json.loads((body.get("input") or body["messages"])[-1]["content"]) == context
    assert body["tools"] == [spec["tool"]]
    if role == "PI":
        assert "title" not in text and "held-out" not in text and "boundary cases" in text
    elif role == "CB":
        assert VERIFICATION_DESCRIPTION not in text
        assert json.dumps(body).count(VERIFICATION_DESCRIPTION) == 1
    else:
        assert "independent Scientific Critic" in text
        assert "unattended" not in text and "Principal Investigator" not in text
        assert "successful exit alone" in text


@pytest.mark.asyncio
@pytest.mark.parametrize("protocol", ["responses", "chat_completions"])
@pytest.mark.parametrize("invalid", [True, False])
async def test_format_fallback_preserves_schema_and_validator(
        monkeypatch, tmp_path, protocol, invalid):
    policy = (ScientistResponsesPolicy(model="fixture", scientific_tools=[]) if protocol == "responses"
              else ScientistGatewayPolicy(model="fixture", mode="science_agent", scientific_tools=[]))
    relay = SimpleNamespace(base_url="http://fixture", token="unused", calls=0, policy=policy)
    profile = SimpleNamespace(model=SimpleNamespace(protocol=protocol, model="fixture"),
                              budget=SimpleNamespace(request_seconds=2, model_calls=8))
    plan = {"summary": "Test supplied files", "deliverable": "tool", "needs_input": [],
            "steps": [{"id": "check", "title": "Check", "acceptance": "Tests pass",
                       "verification": "invented" if invalid else "execution"}]}
    requests = []

    def respond(request):
        body = json.loads(request.content)
        requests.append(body)
        relay.calls += 1
        if len(requests) == 1:
            return httpx.Response(422)
        content = json.dumps(plan)
        if protocol == "responses":
            answer = {"model": "fixture", "status": "completed", "output": [
                {"type": "message", "role": "assistant", "status": "completed",
                 "content": [{"type": "output_text", "text": content}]}]}
        else:
            answer = {"model": "fixture", "choices": [{"finish_reason": "stop",
                      "message": {"role": "assistant", "content": content}}]}
        return httpx.Response(200, json=answer)

    original = httpx.AsyncClient
    monkeypatch.setattr(research.httpx, "AsyncClient",
                        lambda **kw: original(transport=httpx.MockTransport(respond), **kw))
    call = research.AutonomousResearch(None, "fixture", {}).consult(
        "CB", {"objective": "Build a reusable CSV validator."}, profile, relay, tmp_path)
    if invalid:
        with pytest.raises(RoleOutputError):
            await call
    else:
        assert json.loads(await call) == plan
    assert len(requests) == 2
    assert "tools" in requests[0] and "tools" not in requests[1]
    assert requests[1]["tool_choice"] == "none"
    assert all(json.dumps(row).count(VERIFICATION_DESCRIPTION) == 1 for row in requests)
    sent = [row.get("instructions") or row["messages"][0]["content"] for row in requests]
    assert "return_research_plan" not in sent[1] and "Exact response schema" in sent[1]
    recorded = [json.loads(p.read_text())["instructions"] for p in (tmp_path/"role_contexts").glob("*.json")]
    assert len(recorded) == 2 and all(fingerprint(s) in recorded for s in sent)
