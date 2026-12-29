"""Semantic Scholar response contracts using only inert catalogue records."""
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
import requests


def _load(name):
    # Load just the adapter, keeping optional integrations out of these tests.
    folder = Path(__file__).resolve().parents[1] / "mcp_tools/tools/search/deepsearch"
    spec = importlib.util.spec_from_file_location("_scholar_fixture." + name, folder / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


with patch.dict(sys.modules, {"_scholar_fixture.response_utils": _load("response_utils")}):
    scholar = _load("semantic_scholar_search")

QUERY = "archive catalogue"
PRIVATE = "private response details"
PAPER = {"title": "Historical index", "url": "https://fixture.invalid/entry",
         "abstract": "A catalogue of books.", "authors": [{"name": "Editor"}],
         "externalIds": {"DOI": "10.0000/catalog", "PubMed": "00123"}}


def response(data, status=200):
    reply = Mock(status_code=status)
    reply.json.return_value = data
    if status >= 400:
        reply.raise_for_status.side_effect = requests.HTTPError(PRIVATE, response=reply)
    return reply


@pytest.fixture(autouse=True)
def transport(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Unexpected HTTP request")

    get = Mock()
    clock = SimpleNamespace(perf_counter=lambda: 0, sleep=Mock())
    monkeypatch.setattr(requests.Session, "request", forbidden)
    monkeypatch.setattr(requests.Session, "get", get)
    monkeypatch.setattr(scholar.SemanticScholarAPIWrapper, "get_api_key", lambda self: None)
    monkeypatch.setattr(scholar, "time", clock)
    return get


def success(max_results=5):
    result = json.loads(scholar.query_semantic_scholar(QUERY, max_results))
    assert result["status"] == "success"
    assert result["execution_context"]["source"] == "semantic_scholar"
    payload = json.loads(result["content"])
    assert payload["query"] == QUERY and payload["count"] == len(payload["results"])
    return payload["results"]


def failed(max_results=5):
    raw = scholar.query_semantic_scholar(QUERY, max_results)
    result = json.loads(raw)
    assert result["status"] == "error" and result["error"]["type"] == "QueryError"
    assert result["file_info"] is None and "content" not in result
    assert PRIVATE not in raw


@pytest.mark.parametrize("payload", [{"data": []}, {"data": [], "total": 0}, {"data": [], "total": "0"}])
def test_only_an_explicit_empty_page_is_successful(transport, payload):
    transport.return_value = response(payload)
    assert success() == []


@pytest.mark.parametrize("status", [302, 403, 429, 503])
def test_http_failure_is_not_an_empty_search(transport, status, caplog):
    transport.return_value = response({"data": []}, status)
    failed()
    assert transport.call_count == (2 if status == 429 else 1)
    assert PRIVATE not in caplog.text


def test_429_retains_the_existing_retry_and_result(transport):
    transport.side_effect = [response(None, 429), response({"data": [PAPER]})]
    assert success()[0]["title"] == PAPER["title"]
    scholar.time.sleep.assert_called_once_with(1)
    assert all(c.kwargs["timeout"] == 15 for c in transport.call_args_list)


@pytest.mark.parametrize("exc", [requests.Timeout(PRIVATE), PermissionError(PRIVATE), ValueError(PRIVATE)])
def test_exceptions_do_not_expose_details_or_trigger_false_success(transport, exc, caplog):
    transport.side_effect = exc
    failed()
    assert PRIVATE not in caplog.text
    assert scholar._semantic_scholar_search(QUERY) == []
    assert scholar.SemanticScholarAPIWrapper().search(QUERY) == []
    assert PRIVATE not in caplog.text


@pytest.mark.parametrize("payload", [
    None, {}, [], {"data": None}, {"data": {}}, {"data": "[]"}, {"data": [], "error": PRIVATE},
    {"data": [], "errors": [PRIVATE]}, {"data": [], "status": "unavailable"},
    {"data": [], "message": "Permission denied"}, {"data": [], "success": False},
    {"data": [], "total": 2}, {"data": [], "total": -1}, {"data": [], "total": True},
    {"data": [], "total": "unknown"}, {"data": [PAPER], "total": 0},
    {"data": [None, {}, {"title": []}, {"title": " "}]},
    {"data": [dict(PAPER, status="error")]},
    {"data": [], "errorMessage": PRIVATE},
    {"data": [dict(PAPER, message="Access denied")]},
    {"data": [dict(PAPER, errorMessage=PRIVATE)]},
])
def test_malformed_and_contradictory_pages_do_not_establish_a_miss(transport, payload):
    transport.return_value = response(payload)
    failed()


def test_no_call_for_invalid_limit(transport):
    failed(0)
    assert not transport.called


def test_public_rows_and_legacy_documents_keep_identifiers(transport):
    transport.return_value = response({"total": 17, "data": [PAPER]})
    record, = success()
    document, = scholar._semantic_scholar_search(QUERY)
    assert document.metadata == record and document.page_content == PAPER["abstract"]
    assert record["doi"] == "10.0000/catalog" and record["pmid"] == "00123"
    assert record["source"] == "semantic_scholar" and record["published_date"] is None
    assert record["authors"] == ["Editor"]


def test_invalid_optional_fields_do_not_drop_valid_neighbours(transport):
    row = dict(PAPER, authors=[None, {}, {"name": "Editor"}], abstract=None, externalIds=None,
               publicationDate=1999, openAccessPdf=42)
    transport.return_value = response({"data": [{}, row, {"title": "Second index"}, PAPER]})
    first, second = success(2)
    assert first["authors"] == ["Editor"] and first["abstract"] == ""
    assert first["published_date"] is None and first["pmid"] == first["doi"] == ""
    assert second["title"] == "Second index"
    assert transport.call_args.kwargs["params"]["limit"] == 2


@pytest.mark.parametrize(("external", "expected"), [
    ({"PubMed": 321}, "321"), ({"PMID": "222"}, "222"), ({"PubMed": True}, ""),
    ({"PubMedCentral": "0008"}, ""), ({"PubMed": "none"}, ""), ({"PubMed": "0"}, ""),
])
def test_only_explicit_numeric_identifiers_are_used(transport, external, expected):
    transport.return_value = response({"data": [dict(PAPER, externalIds=external, publicationDate="1999-01-20")]})
    record, = success()
    assert record["pmid"] == expected and record["doi"] == ""
    assert record["published_date"] == "1999-01-20"
