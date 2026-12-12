"""A provider quota rejection must not consume the remaining Scientist budget."""
import json

import httpx
import pytest

from agent.harness.gateway import EvidenceGateway
from agent.harness.messages_bridge import MessagesBridge
from agent.harness.responses_gateway import ResponsesGateway, ResponsesPolicy
from agent.rsi.engine.model_gateway import GatewayPolicy


@pytest.mark.asyncio
@pytest.mark.parametrize("protocol", ["chat", "messages", "responses"])
@pytest.mark.parametrize("stop", [False, True])
async def test_buffered_quota_rejection_limits_physical_requests(tmp_path, protocol, stop):
    upstream_calls = []

    async def upstream(request):
        upstream_calls.append(request)
        return httpx.Response(429, json={"error": {"message": "Provider rate limit"}})

    policy = GatewayPolicy(model="fixture", mode="science_agent", scientific_tools=set(),
                           max_tokens=4096, thinking="disabled")
    cls = EvidenceGateway
    route = "/chat/completions"
    body = {"model": "fixture", "messages": [{"role": "user", "content": "Public fixture"}]}
    if protocol == "messages":
        cls, route = MessagesBridge, "/messages"
        body["max_tokens"] = 4096
    elif protocol == "responses":
        cls, route = ResponsesGateway, "/responses"
        policy = ResponsesPolicy(model="fixture", scientific_tools=set())
        body = {"model": "fixture", "input": "Public fixture", "stream": False}
    evidence = tmp_path / "requests.jsonl"
    options = {"stop_on_rate_limit": True} if stop else {}
    async with cls(policy=policy, upstream_url="https://fixture.invalid/v1",
                   api_key="fixture", output=evidence,
                   transport=httpx.MockTransport(upstream), **options) as gateway:
        async with httpx.AsyncClient(trust_env=False) as client:
            for _ in range(2):
                response = await client.post(gateway.base_url + route, json=body,
                    headers={"Authorization": "Bearer " + gateway.token})
                assert response.status_code == (400 if stop else 429), response.text
                assert "upstream_http_429" in response.text
                if stop:
                    from agent.harness.failure_summary import research_failure

                    with pytest.raises(httpx.HTTPStatusError) as caught:
                        response.raise_for_status()
                    failure = research_failure(evidence, caught.value)
                    assert failure["http_status"] == 429
                    assert failure["code"] == "rate_limit"
        expected_calls = 1 if stop else 2
        assert gateway.calls == len(upstream_calls) == expected_calls
    rows = [json.loads(line) for line in evidence.read_text().splitlines()]
    actual = [row for row in rows if row["event"] == "response"]
    assert len(actual) == expected_calls
    assert all(row["status"] == 429 and not row["completed"] for row in actual)
    assert sum(row["event"] == "upstream_retry_suppressed" for row in rows) == int(stop)


def fixture_response(role, protocol):
    from test_scientist_role_output import response_for, specification
    body = response_for(specification(role, protocol))
    if protocol == "responses":
        body["id"] = "resp_role"
        body["output"][0]["id"] = "reason_role"
        body["output"][1].update(id="fc_role", call_id="call_role")
    return httpx.Response(200, json=body)


@pytest.mark.asyncio
@pytest.mark.parametrize("protocol", ["chat_completions", "responses"])
@pytest.mark.parametrize("role,message,delay,budget,seconds,persistent,expected", [
    ("SC", "Too many requests", "0", 8, 10, False, 2),
    ("SC", "Too many requests", "0", 8, 10, True, 2),
    ("SC", "Too many requests", "60", 8, 100, False, 1),
    ("SC", "Too many requests", "4", 8, 2, False, 1),
    ("SC", "Too many requests", "0", 1, 10, False, 1),
    ("SC", "Rate limit exceeded: free-models-per-day.", "0", 8, 10, False, 1),
    ("PI", "Too many requests", "0", 8, 10, False, 2),
    ("PI", "Too many requests", "0", 6, 10, False, 1),
    ("CB", "Too many requests", "0", 8, 10, False, 2),
    ("CB", "Too many requests", "0", 5, 10, False, 1),
    ("REVIEW", "Too many requests", "0", 8, 10, False, 1),
])
async def test_typed_role_replays_only_its_own_short_lived_throttle(
        tmp_path, protocol, role, message, delay, budget, seconds, persistent, expected):
    import time
    from types import SimpleNamespace
    from agent.harness.autonomous_research import AutonomousResearch
    from agent.harness.review_rate_limit import RoleRateLimitRetry
    from test_scientist_role_output import body_for, policy_for

    seen = []
    async def upstream(request):
        assert RoleRateLimitRetry.header not in request.headers
        seen.append(json.loads(request.content))
        if len(seen) == 1 or persistent:
            return httpx.Response(429, headers={"Retry-After": delay}, json={"error": {"message": message}})
        return fixture_response(role, protocol)

    cls = ResponsesGateway if protocol == "responses" else EvidenceGateway
    evidence = tmp_path / "calls.jsonl"
    profile = SimpleNamespace(model=SimpleNamespace(protocol=protocol, model="fixture"),
                              budget=SimpleNamespace(request_seconds=2, model_calls=budget))
    async with cls(policy=policy_for(protocol), upstream_url="https://fixture.invalid/v1",
                   api_key="fixture", output=evidence, transport=httpx.MockTransport(upstream),
                   stop_on_rate_limit=True) as relay:
        relay.role_rate_limit_retry = (RoleRateLimitRetry(role, time.monotonic() + seconds) if role in {"PI", "CB", "SC"} else None)
        run = AutonomousResearch(None, "fixture", {}).consult(
            role, {"objective": "Inspect the synthetic results."}, profile, relay, tmp_path)
        if expected == 2 and not persistent:
            answer = await run
            if role == "PI":
                assert answer == body_for("PI")["direction"]
            else:
                assert json.loads(answer) == body_for(role)
        else:
            with pytest.raises(httpx.HTTPStatusError):
                await run
        assert len(seen) == relay.calls == expected
        if expected == 2:
            assert seen[0] == seen[1]
        rows = [json.loads(line) for line in evidence.read_text().splitlines()]
        assert sum(r["event"] == "role_rate_limit_backoff" for r in rows) == expected - 1
        from agent.harness.events import audit_requests
        audit = audit_requests(evidence)
        assert audit["model_calls"] == expected
        assert audit["passed"] == (expected == 2 and not persistent), audit
        if audit["passed"]:
            assert audit["role_rate_limit_recovery"] == {"valid": True, "recovered_calls": [
                {"role": role, "failed_call": 1, "successful_call": 2}]}
            assert audit["uninterrupted_passed"] is False
            check_tampered_recovery(evidence, rows)


@pytest.mark.asyncio
async def test_cancelling_sc_backoff_never_authorizes_a_request():
    import asyncio
    import time
    from types import SimpleNamespace
    from agent.harness.review_rate_limit import RoleRateLimitRetry
    retry = RoleRateLimitRetry("SC", time.monotonic() + 30)
    retry.observe(4, {}, [])
    assert retry.delay == 5
    relay = SimpleNamespace(calls=4, record=lambda _: None)
    assert await retry.authorize(relay, 4) is None  # An earlier role owns that 429.
    task = asyncio.create_task(retry.authorize(relay, 3))
    await asyncio.sleep(0)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert retry.ticket is None
    assert await retry.authorize(relay, 3) is None


def test_provider_retry_after_http_dates_and_malformed_values(monkeypatch):
    from agent.harness import review_rate_limit
    monkeypatch.setattr(review_rate_limit.time, "time", lambda: 1445412470)
    assert review_rate_limit.retry_delay("Wed, 21 Oct 2015 07:28:00 GMT") == 10
    assert review_rate_limit.retry_delay("please retry later") is None


def check_tampered_recovery(path, records):
    import copy
    from agent.harness.events import audit_requests
    for mutation in ("missing_backoff", "duplicate_backoff", "wrong_role", "source", "payload", "other_error",
                     "over_budget", "both_policies", "unsuccessful", "second_failure", "quota", "unmarked",
                     "swapped_order", "wrong_parent", "duplicate_success"):
        rows = copy.deepcopy(records)
        first, second = [row for row in rows if row["event"] == "request"]
        first_response, success = [row for row in rows if row["event"] == "response"]
        (rejection,) = [row for row in rows if row["event"] == "upstream_rejection"]
        (backoff,) = [row for row in rows if row["event"] == "role_rate_limit_backoff"]
        if mutation == "missing_backoff": rows.remove(backoff)
        if mutation == "duplicate_backoff": rows.append(backoff)
        if mutation == "wrong_role": second["role_output"] = "CB" if first["role_output"] == "PI" else "PI"
        if mutation == "source": second["role_route_sha256"] = "f" * 64
        if mutation == "payload": second["request_sha256"] = "f" * 64
        if mutation == "other_error": rows.append({"event": "transport_error", "call": 2})
        if mutation == "over_budget": first["role_model_call_limit"] = second["role_model_call_limit"] = 1
        if mutation == "both_policies": first["recovery_policy"] = "other"
        if mutation == "unsuccessful": success["completed"] = False
        if mutation == "second_failure":
            rows.extend([{**first, "call": 3}, {**first_response, "call": 3}])
        if mutation == "quota": rejection["reported_signals"].append("quota")
        if mutation == "unmarked": del second["role_retry_of"]
        if mutation == "swapped_order": rows.remove(backoff); rows.append(backoff)
        if mutation == "wrong_parent": second["role_retry_of"] = 0
        if mutation == "duplicate_success": rows.append(success)
        sample = path.with_name(mutation + ".jsonl")
        sample.write_text("".join(json.dumps(row) + "\n" for row in rows))
        assert audit_requests(sample)["passed"] is False, mutation


def test_relay_stays_locked_until_the_ticketed_sc_receives_a_valid_response(tmp_path):
    from types import SimpleNamespace
    from agent.harness.review_rate_limit import RoleRateLimitRetry
    import time
    relay = EvidenceGateway(policy=GatewayPolicy(model="fixture", mode="science_agent", scientific_tools=[]),
                            upstream_url="https://fixture.invalid/v1", api_key="fixture", output=tmp_path/"log")
    relay._rate_limited = True
    relay.calls = 4
    retry = relay.role_rate_limit_retry = RoleRateLimitRetry("SC", time.monotonic() + 30)
    retry.ticket = "trusted"
    retry.rejected_call = 4
    anonymous = SimpleNamespace(headers={})
    request = SimpleNamespace(headers={retry.header: retry.ticket})
    assert relay.rate_limit_blocks(anonymous)
    assert not relay.rate_limit_blocks(request)
    assert relay.rate_limit_blocks(request) and relay.rate_limit_blocks(anonymous)
    relay.record({"event": "response", "call": 4, "completed": True, "status": 200})
    assert relay.rate_limit_blocks(anonymous)
    relay.record({"event": "response", "call": 5, "completed": False, "status": 429})
    assert relay.rate_limit_blocks(anonymous)

@pytest.mark.asyncio
@pytest.mark.parametrize("protocol", ["chat_completions", "responses"])
async def test_pi_cb_sc_recover_independently_in_one_episode(tmp_path, protocol):
    import time
    from types import SimpleNamespace
    from agent.harness.autonomous_research import AutonomousResearch
    from agent.harness.events import audit_requests
    from agent.harness.review_rate_limit import RoleRateLimitRetry
    from test_scientist_role_output import policy_for

    roles = ["PI", "CB", "SC"]
    calls = []
    async def upstream(request):
        calls.append(json.loads(request.content))
        role = roles[(len(calls) - 1) // 2]
        if len(calls) % 2:
            return httpx.Response(429, headers={"Retry-After": "0"}, json={"error": {"message": "Rate limit"}})
        return fixture_response(role, protocol)

    evidence = tmp_path / "roles.jsonl"
    config = SimpleNamespace(model=SimpleNamespace(protocol=protocol, model="fixture"),
                             budget=SimpleNamespace(request_seconds=2, model_calls=12))
    cls = ResponsesGateway if protocol == "responses" else EvidenceGateway
    async with cls(policy=policy_for(protocol), upstream_url="https://fixture.invalid/v1", api_key="fixture",
                   output=evidence, transport=httpx.MockTransport(upstream), stop_on_rate_limit=True) as relay:
        policy = relay.policy.policy
        policy.max_calls = config.budget.model_calls
        for role in roles:
            relay.role_rate_limit_retry = RoleRateLimitRetry(role, time.monotonic() + 30)
            await AutonomousResearch(None, "fixture", {}).consult(
                role, {"objective": "Inspect the synthetic results."}, config, relay, tmp_path)
        assert relay.calls == 6
    result = audit_requests(evidence)
    assert result["passed"] and result["model_calls"] == 6 and not result["uninterrupted_passed"]
    assert result["role_rate_limit_recovery"]["recovered_calls"] == [
        {"role": r, "failed_call": 2*i+1, "successful_call": 2*i+2} for i, r in enumerate(roles)]
    assert calls[::2] == calls[1::2]
    rows = [json.loads(line) for line in evidence.read_text().splitlines()]
    markers = [r for r in rows if r["event"] == "role_rate_limit_backoff"]
    markers[0]["role"], markers[1]["role"] = markers[1]["role"], markers[0]["role"]
    swapped = tmp_path / "swapped.jsonl"
    swapped.write_text("".join(json.dumps(row) + "\n" for row in rows))
    assert not audit_requests(swapped)["passed"]


def test_historical_sc_only_receipt_remains_auditable(tmp_path):
    from agent.harness.events import audit_requests
    first = {"event": "request", "call": 1, "role_output": "SC", "role_output_policy": "typed_scientist_output.v1",
             "model": "fixture", "transport": "buffered_complete_response_v1", "sc_route_sha256": "1" * 64,
             "sc_model_call_limit": 6, "request_sha256": "2" * 64}
    rows = [first, {"event": "upstream_rejection", "call": 1, "status": 429, "reported_signals": ["rate_limit"]},
            {"event": "response", "call": 1, "status": 429, "completed": False},
            {"event": "sc_rate_limit_backoff", "call": 1, "delay_seconds": 5},
            {**first, "call": 2, "sc_retry_of": 1}, {"event": "response", "call": 2, "completed": True, "status": 200}]
    evidence = tmp_path / "legacy.jsonl"
    evidence.write_text("".join(json.dumps(row) + "\n" for row in rows))
    before = evidence.read_bytes()
    result = audit_requests(evidence)
    assert result["passed"] and result["model_calls"] == 2
    assert result["sc_rate_limit_recovery"] == {"valid": True, "failed_call": 1, "successful_call": 2}
    assert evidence.read_bytes() == before
