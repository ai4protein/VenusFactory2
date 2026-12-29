"""Local transport failures and synthetic catalogue entries. No live requests."""
import json
from unittest.mock import Mock

import pytest
import requests

from mcp_tools.tools.search.deepsearch import fda_search as provider
from mcp_tools.tools.search.deepsearch.fda import fda_query as client

DETAIL = "private provider detail"
TERM = "catalogue"
EMPTY = {"error": "No results found", "results": []}


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    def blocked(*args, **kwargs):
        pytest.fail("unexpected network access")

    monkeypatch.setattr(requests.Session, "request", blocked)
    monkeypatch.setattr(client, "load_dotenv", lambda: None)
    monkeypatch.delenv("FDA_API_KEY", raising=False)


def local(status, data):
    value = requests.Response()
    value.status_code = status
    value.url = "https://example.invalid/" + DETAIL
    value._content = json.dumps(data).encode()
    return value


@pytest.mark.parametrize(
    "code,body",
    [
        (400, {"error": DETAIL}), (403, {}), (404, {}), (500, {}),
        (404, {"error": {"code": "MISSING_ROUTE", "message": DETAIL}}),
        (200, {}), (200, {"error": DETAIL}), (200, []),
    ],
)
def test_unsuccessful_exchange_is_never_a_confirmed_miss(code, body, monkeypatch):
    get = Mock(return_value=local(code, body))
    monkeypatch.setattr(client.requests, "get", get)
    api = client.FDAQuery(api_key="fixture", use_cache=False)
    result = api._make_request("https://example.invalid/", {})
    assert DETAIL not in str(result) and result.get("error")
    assert result != EMPTY and get.call_count == 1


def test_recognized_not_found_remains_an_empty_page(monkeypatch):
    get = Mock(return_value=local(404, {"error": {"code": "NOT_FOUND", "message": "No matches found!"}}))
    monkeypatch.setattr(client.requests, "get", get)
    api = client.FDAQuery(api_key="fixture", use_cache=False)
    assert api._make_request("https://example.invalid/", {}) == EMPTY
    assert get.call_count == 1


@pytest.mark.parametrize("last", [200, 429, 500])
def test_rate_limit_retries_at_most_once(last, monkeypatch):
    # A third exchange raises immediately, so even the old recursive implementation stops.
    get = Mock(side_effect=[local(429, {}), local(last, {"results": []})])
    monkeypatch.setattr(client.requests, "get", get)
    waits = []
    monkeypatch.setattr(client.time, "sleep", waits.append)
    api = client.FDAQuery(api_key="fixture", use_cache=False)
    value = api._make_request("https://example.invalid/", {})
    assert get.call_count == 2 and waits == [60]
    assert bool(value.get("error")) == (last != 200)
    assert DETAIL not in str(value)


def test_transport_exception_redacts_parameters(monkeypatch):
    monkeypatch.setattr(client.requests, "get", Mock(side_effect=requests.Timeout(DETAIL)))
    api = client.FDAQuery(api_key="fixture", use_cache=False)
    params = {"search": TERM}
    result = api._make_request("https://example.invalid/", params)
    assert result["error"] and DETAIL not in str(result)
    assert params == {"search": TERM}


def test_cache_parent_is_created_in_an_empty_runtime(tmp_path):
    cache = client.FDACache(str(tmp_path / "private" / "nested"))
    cache.set("index", {}, {"results": []})
    assert cache.get("index", {}) == {"results": []}


@pytest.mark.parametrize(
    "problem",
    [
        None, "bad", {}, {"results": "bad"}, {"error": DETAIL}, {"success": False, "results": []},
        {"status": "unavailable", "results": []}, {"error": DETAIL, "results": []},
        {"message": "Permission denied", "results": []}, {"errors": [DETAIL], "results": []},
        {"errorMessage": DETAIL, "results": []},
        {"results": [{"errors": [DETAIL], "openfda": {"brand_name": ["Stale"]}}]},
        {"results": [{"status": "failed", "openfda": {"brand_name": ["Stale"]}}]},
        {"results": [{}]}, {"results": [None]}, {"results": [{"error": DETAIL}]},
        {"results": [{"openfda": {"brand_name": []}}]}, TimeoutError(DETAIL),
    ],
)
def test_failed_or_unusable_primary_stops_before_secondary(problem, monkeypatch):
    api = Mock()
    if isinstance(problem, Exception):
        api.query.side_effect = problem
    else:
        api.query.return_value = problem
    api.query_drug_events.return_value = EMPTY
    monkeypatch.setattr(provider, "FDAQuery", lambda: api)
    result = json.loads(provider.query_fda(TERM))
    assert result["status"] == "error" and DETAIL not in str(result)
    assert api.query.call_count == 1
    api.query_drug_events.assert_not_called()


@pytest.mark.parametrize("page", [EMPTY, {"results": []}])
def test_all_empty_is_successful(page, monkeypatch):
    api = Mock()
    api.query.return_value = page
    api.query_drug_events.return_value = page
    monkeypatch.setattr(provider, "FDAQuery", lambda: api)
    reply = json.loads(provider.query_fda(TERM))
    assert reply["status"] == "success" and json.loads(reply["content"])["results"] == []
    assert 1 <= api.query.call_count <= 5 and api.query_drug_events.call_count == 1


@pytest.mark.parametrize("bad", [None, {}, {"error": DETAIL}, {"results": [{}]}, {"results": [{"error": DETAIL}]}])
def test_unavailable_secondary_does_not_suggest_an_empty_primary_search(bad, monkeypatch):
    api = Mock()
    api.query.return_value = EMPTY
    api.query_drug_events.return_value = bad
    monkeypatch.setattr(provider, "FDAQuery", lambda: api)
    reply = json.loads(provider.query_fda(TERM))
    assert reply["status"] == "error" and DETAIL not in str(reply)


def test_valid_primary_is_retained_when_one_record_is_unreadable(monkeypatch):
    api = Mock()
    row = {"openfda": {"brand_name": ["Edition"]}, "description": ["Catalogue entry"]}
    api.query.return_value = {"results": [None, row, {}, row]}
    monkeypatch.setattr(provider, "FDAQuery", lambda: api)
    reply = json.loads(provider.query_fda(TERM, 1))
    assert reply["status"] == "success"
    data = json.loads(reply["content"])
    assert data["count"] == len(data["results"]) == 1 and data["results"][0]["title"] == "Edition"
    api.query_drug_events.assert_not_called()


@pytest.mark.parametrize("name", ["Edition", ["Edition"]])
def test_scalar_and_list_metadata_keep_the_label_intact(monkeypatch, name):
    api = Mock()
    api.query.return_value = EMPTY
    record = {"patient": {"drug": [{"medicinalproduct": name, "drugindication": "Archive"}]}}
    api.query_drug_events.return_value = {"results": [record]}
    monkeypatch.setattr(provider, "FDAQuery", lambda: api)
    result = json.loads(provider.query_fda(TERM))
    data = json.loads(result["content"])
    assert data["results"][0]["title"] == "Edition"
    assert "Archive" in data["results"][0]["abstract"]


@pytest.mark.parametrize("limit,length", [(0, 0), (-1, 0), (True, 10), (5, -1), (4, "0")])
def test_invalid_limits_block_provider(limit, length, monkeypatch):
    api = Mock()
    monkeypatch.setattr(provider, "FDAQuery", api)
    result = json.loads(provider.query_fda(TERM, limit, length))
    assert result["status"] == "error"
    api.assert_not_called()
