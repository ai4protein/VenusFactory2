"""Throttling is an unavailable search, never a zero-hit bibliography."""
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import requests

from agent.graph.search_results import confirmed_empty, search_outcome
from backend.web_v2.plaza_tools import _search_rows
from mcp_tools.tools.search.deepsearch import semantic_scholar_search as scholar


@pytest.fixture
def transport(monkeypatch):
    get = Mock()
    clock = SimpleNamespace(perf_counter=lambda: 0, sleep=Mock())
    monkeypatch.setattr(requests.Session, "get", get)
    monkeypatch.setattr(scholar.SemanticScholarAPIWrapper, "get_api_key", lambda self: None)
    monkeypatch.setattr(scholar, "time", clock)
    return get, clock


def reply(status, retry=None):
    result = Mock(status_code=status, headers={} if retry is None else {"Retry-After": retry})
    if status == 429:
        result.raise_for_status.side_effect = requests.HTTPError("PRIVATE", response=result)
    else:
        result.json.return_value = {"data": [], "total": 0}
    return result


@pytest.mark.parametrize("retry", ["3", "0", "unknown", None])
def test_anonymous_retry_is_bounded_and_recovers_a_confirmed_empty_response(transport, retry):
    get, clock = transport
    get.side_effect = [reply(429, retry), reply(200)]
    raw = scholar.query_semantic_scholar("publication year")
    clock.sleep.assert_called_once_with(3 if retry == "3" else 1)
    assert get.call_count == 2 and confirmed_empty(raw)
    assert _search_rows(raw) == ([], False)


@pytest.mark.parametrize("retry", ["6", "3600", "9" * 5000, "Wed, 21 Oct 2099 07:28:00 GMT"])
def test_do_not_retry_before_a_long_provider_wait_expires(transport, retry):
    get, clock = transport
    get.return_value = reply(429, retry)
    raw = scholar.query_semantic_scholar("PRIVATE")
    assert get.call_count == 1
    clock.sleep.assert_not_called()
    assert not confirmed_empty(raw) and not search_outcome(raw).ok
    value = json.loads(raw)
    assert value["status"] == "error" and value["error"]["type"] == "QueryError"
    assert value["error"]["code"] == "rate_limited" and "PRIVATE" not in raw
    with pytest.raises(ValueError, match="rate limit") as reason:
        _search_rows(raw)
    assert "PRIVATE" not in str(reason.value)


def test_repeated_throttling_has_a_fixed_public_message(transport, caplog):
    get, clock = transport
    get.return_value = reply(429, "PRIVATE")
    raw = scholar.query_semantic_scholar("PRIVATE")
    assert get.call_count == 2 and "PRIVATE" not in raw + caplog.text
    clock.sleep.assert_called_once_with(1)
    assert not confirmed_empty(raw)
    value = json.loads(raw)
    value["error"]["message"] = "PRIVATE"
    with pytest.raises(ValueError, match="rate limit") as reason:
        _search_rows(value)
    assert "PRIVATE" not in str(reason.value)
    assert scholar.SemanticScholarAPIWrapper().search("PRIVATE") == []
