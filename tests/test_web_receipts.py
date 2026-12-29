"""No remote calls. Incomplete searches must remain distinguishable from verified misses."""

import asyncio
import json
from contextlib import asynccontextmanager

import httpx
import pytest

from agent.graph.research.search import _summarize_query_results
from agent.graph.search_results import confirmed_empty, search_outcome
from mcp_tools.tools.search import web_provider as web

PRIVATE = "private provider detail"
HIT = {"title": "Printed catalogue", "url": "https://example.invalid/item"}


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    from backend import scheduler
    from mcp_tools.tools import runtime_tool_policy as policy

    @asynccontextmanager
    async def slot(*args, **kwargs):
        yield "offline"

    monkeypatch.setattr(scheduler, "resource_slot", slot)
    monkeypatch.setattr(policy, "assert_tool_allowed", lambda name: None)
    monkeypatch.setattr(policy, "is_tool_allowed", lambda name: True)
    for key in ("SERPAPI_API_KEY", "TAVILY_API_KEY"):
        monkeypatch.setenv(key, "dummy-test")
    monkeypatch.delenv("VENUS_SEARCH_PROVIDER", raising=False)

    def missing(*args, **kwargs):
        pytest.fail("network access attempted")

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", missing)


def fixture(monkeypatch, value):
    client = httpx.AsyncClient
    seen = []

    def handle(request):
        seen.append(request.url.host)
        return httpx.Response(200, **({"content": value} if isinstance(value, bytes) else {"json": value}))

    def local(**kwargs):
        return client(transport=httpx.MockTransport(handle), **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", local)
    return seen


def ask(provider="auto"):
    return json.loads(asyncio.run(web.query_web_async("catalogue", 3, provider)))


@pytest.mark.parametrize(
    "provider,response",
    [
        ("tavily", {}),
        ("tavily", {"results": [], "error": PRIVATE}),
        ("tavily", {"results": [None, {}]}),
        ("tavily", {"results": {}}),
        ("tavily", {"results": [{"title": PRIVATE, "url": "unusable"}]}),
        ("serpapi", {"search_metadata": {"status": "Processing"}}),
        ("serpapi", {"search_metadata": {"status": "Processing"}, "organic_results": []}),
        ("serpapi", {"search_metadata": {"status": "Error"}, "organic_results": [HIT]}),
        ("serpapi", {"search_metadata": {"status": "Success"}}),
        ("serpapi", {"organic_results": [None, {}]}),
        ("bing", b"<html><body>Temporary error</body></html>"),
        ("bing", b"<rss><channel><item><title>no link</title></item></channel></rss>"),
        ("bing", b"<rss/>"),
    ],
)
def test_unreadable_or_unsuccessful_response_is_not_a_miss(provider, response, monkeypatch):
    seen = fixture(monkeypatch, response)
    reply = ask(provider)
    assert len(seen) == 1
    assert PRIVATE not in str(reply)
    assert not confirmed_empty(reply)
    assert reply["status"] == "error"


@pytest.mark.parametrize(
    "provider,response",
    [
        ("tavily", {"results": []}),
        ("serpapi", {"search_metadata": {"status": "Success"}, "organic_results": []}),
        ("serpapi", {"search_metadata": {"status": "Success"},
                    "search_information": {"organic_results_state": "Fully empty"}}),
        ("bing", b"<rss><channel/></rss>"),
    ],
)
def test_empty_is_still_a_successful_search(provider, response, monkeypatch):
    seen = fixture(monkeypatch, response)
    value = ask(provider)
    assert len(seen) == 1 and confirmed_empty(value)
    assert search_outcome(value) == (True, [])


@pytest.mark.parametrize("unavailable", [TimeoutError(PRIVATE), PermissionError(PRIVATE)])
@pytest.mark.parametrize("other", [[], [HIT]])
@pytest.mark.parametrize("first", [True, False])
def test_attempt_order_keeps_hits_and_reports_partial_coverage(first, other, unavailable, monkeypatch):
    seen = []

    async def fetch(name, *args):
        seen.append(name)
        if (name == "tavily") == first:
            raise unavailable
        return other

    monkeypatch.setattr(web, "_provider_search", fetch)
    raw = ask()
    assert PRIVATE not in str(raw)
    assert not confirmed_empty(raw)
    complete = bool(other and not first)
    assert seen == (["tavily"] if complete else ["tavily", "serpapi"])
    assert raw["status"] == ("success" if other else "error")
    assert search_outcome(raw) == (complete, other)
    if other:
        caption = _summarize_query_results("catalogue", other, [("query_web", {}, raw)], "en")
        assert ("Partial" in caption) == (not complete)
        assert "web" in caption and "1 record" in caption


@pytest.mark.parametrize("where", ["outer", "inner"])
@pytest.mark.parametrize(
    "attempts", [None, 0, [], [None], [{}], [{"status": "timeout"}],
                  [{"status": "completed"}], [{"status": "failed"}, {"status": "empty"}]],
)
def test_ambiguous_attempts_do_not_establish_a_miss(where, attempts):
    inner = {"count": 0, "results": []}
    reply = {"status": "success", "content": inner}
    (reply if where == "outer" else inner)["attempts"] = attempts
    assert not confirmed_empty(reply)
    assert search_outcome(reply) == (False, [])


@pytest.mark.parametrize("status", ["error", "unavailable", "failed", "timeout", "denied"])
def test_partial_hits_from_another_attempt_remain_available(status):
    payload = {"count": 1, "results": [HIT], "attempts": [
        {"provider": "first", "status": status}, {"provider": "second", "status": "completed"},
    ]}
    raw = {"status": "success", "content": json.dumps(payload)}
    assert not confirmed_empty(raw)
    assert search_outcome(raw) == (False, [HIT])
    assert search_outcome({"status": "error", "content": raw}) == (False, [])
    assert search_outcome({"status": "partial", "results": [HIT]}) == (False, [HIT])


@pytest.mark.parametrize("provider", ["tavily", "serpapi", "bing"])
def test_invalid_items_do_not_hide_a_valid_result(provider, monkeypatch):
    response = {
        "tavily": {"results": [None, HIT]},
        "serpapi": {"organic_results": [{}, HIT]},
        "bing": (b"<rss><channel><item/><item><title>Printed catalogue</title>"
                 b"<link>https://example.invalid/item</link></item></channel></rss>"),
    }[provider]
    seen = fixture(monkeypatch, response)
    reply = ask(provider)
    outcome = search_outcome(reply)
    assert len(seen) == 1 and outcome.ok and len(outcome.items) == 1
    assert outcome.items[0]["url"] == HIT["url"]


@pytest.mark.parametrize("provider,field", [("tavily", "results"), ("serpapi", "organic_results")])
@pytest.mark.parametrize("error", [{"errors": [PRIVATE]}, {"message": "Permission denied"},
                                    {"message": "Too many requests"}, {"errorMessage": PRIVATE}])
@pytest.mark.parametrize("items", [[], [HIT]])
def test_explicit_failure_is_neither_a_miss_nor_a_citation(provider, field, error, items, monkeypatch):
    fixture(monkeypatch, {field: items, **error})
    result = ask(provider)
    assert result["status"] == "error" and not confirmed_empty(result) and PRIVATE not in str(result)
    assert not confirmed_empty({"results": [], **error})
    assert not search_outcome({"results": [HIT], **error}).items


@pytest.mark.parametrize("provider,field", [("tavily", "results"), ("serpapi", "organic_results")])
@pytest.mark.parametrize("fault", [
    {"status": "error", "error": PRIVATE}, {"errors": [PRIVATE]}, {"message": "Access denied"},
    {"status": " UNAVAILABLE "}, {"success": False},
])
@pytest.mark.parametrize("other", [[], [HIT]])
def test_error_details_with_url_cannot_turn_into_references(provider, field, fault, other, monkeypatch):
    row = {"title": "Service help", "url": "https://example.invalid/error", **fault}
    fixture(monkeypatch, {field: [row, *other]})
    result = ask(provider)
    assert result["status"] == ("success" if other else "error")
    assert not confirmed_empty(result)
    assert PRIVATE not in str(result) and "Service help" not in str(result)
    assert [v["url"] for v in search_outcome(result).items] == [v["url"] for v in other]
    for value in [row, {"metadata": row}, {"metadata": fault, **row}]:
        assert not search_outcome({"results": [value]}).items


@pytest.mark.parametrize("message", ["Success", "No records found", "Request completed", ""])
def test_informational_messages_and_record_titles_are_not_errors(monkeypatch, message):
    data = {"message": message, "results": [{**HIT, "title": "Permission denied"}]}
    fixture(monkeypatch, data)
    result = search_outcome(ask("tavily"))
    assert result.ok and result.items[0]["title"] == "Permission denied"
