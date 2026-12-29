"""Local HTML fixtures for the existing DuckDuckGo search and its legacy list helper."""

import json
import logging
from types import SimpleNamespace
from urllib.parse import quote

import pytest

from mcp_tools.tools.search.deepsearch import duckduckgo_search as ddg

QUERY = "private text β"
DETAILS = "private-provider-message"
URL = "https://example.invalid/library"
TEXT = "A library catalogue with annotated entries and references."
SUMMARY = "Library summary"


def result(url=URL, title="Library"):
    return (
        f'<div class="result"><h2 class="result__title"><a class="result__a" href="{url}">{title}</a></h2>'
        f'<a class="result__snippet">{SUMMARY}</a></div>'
    )


def response(text, status=200):
    return SimpleNamespace(status_code=status, text=text)


PAGE = response(f"<html><script>discard</script><p>{TEXT}</p></html>")


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def block(*args, **kwargs):
        pytest.fail("Unexpected network access")

    monkeypatch.setattr(ddg.requests.Session, "request", block)


def fake(monkeypatch, first, pages=None):
    calls = []

    def get(url, headers, timeout):
        calls.append((url, timeout))
        if len(calls) == 1:
            reply = first
        elif pages is not None and url in pages:
            reply = pages[url]
        else:
            pytest.fail("Unexpected result-page request")
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(ddg.requests, "get", get)
    return calls


def search(limit=5):
    return ddg.query_duckduckgo(QUERY, limit)


def unpack(raw):
    outer = json.loads(raw)
    assert outer["status"] == "success" and outer["execution_context"]["source"] == "duckduckgo"
    assert outer["execution_context"]["query_time_ms"] >= 0
    inner = json.loads(outer["content"])
    assert inner["query"] == QUERY and inner["count"] == len(inner["results"])
    return inner


def failure(raw):
    assert DETAILS not in raw and QUERY not in raw
    outer = json.loads(raw)
    assert outer["status"] == "error" and outer["file_info"] is None
    assert outer["error"]["type"] == "QueryError"
    assert "content" not in outer


@pytest.mark.parametrize(
    "reply",
    [
        ddg.requests.Timeout(DETAILS),
        PermissionError(DETAILS),
        ValueError(DETAILS),
        response(result(), 403),
        response(result(), 429),
        response(result(), 503),
        response("", 202),
        response(""),
        response(None),
        response("not a search page"),
        response("<html><body>Service unavailable</body></html>"),
        response('<div class="result">Missing link and title</div>'),
        response('<div class="no-results__message"></div>'),
        response("<h1>No results</h1>"),
        response(result("")),
        response(result("/unresolved")),
        response(result(title=" ")),
    ],
)
def test_unavailable_or_invalid_page_never_confirms_an_empty_search(monkeypatch, reply):
    calls = fake(monkeypatch, reply, {URL: PAGE})
    failure(search())
    assert calls == [("https://duckduckgo.com/html/?q=" + quote(QUERY), 10)]


@pytest.mark.parametrize(
    "body",
    [
        '<div class="result result--no-result"><div class="no-results__message">No results</div></div>',
        '<div class="no-results__message">No matching pages found.</div>',
        '<div class="result result--no-result">No results</div>',
    ],
)
def test_explicit_empty_search_is_successful(monkeypatch, body):
    calls = fake(monkeypatch, response(body))
    assert unpack(search()) == {"query": QUERY, "count": 0, "results": []}
    assert len(calls) == 1


@pytest.mark.parametrize("legacy", [False, True])
@pytest.mark.parametrize("failed", [False, True])
def test_no_query_or_provider_details_in_adapter_logs(monkeypatch, caplog, legacy, failed):
    first = ddg.requests.Timeout(DETAILS) if failed else response(result())
    fake(monkeypatch, first, {URL: PAGE})
    with caplog.at_level(logging.DEBUG, logger=ddg.__name__):
        raw = ddg._duckduckgo_search(QUERY, api_key=DETAILS) if legacy else search()
    assert QUERY not in caplog.text and quote(QUERY) not in caplog.text and DETAILS not in caplog.text
    assert DETAILS not in raw
    if legacy:
        assert isinstance(json.loads(raw), list) and len(json.loads(raw)) == int(not failed)
    elif failed:
        failure(raw)
    else:
        assert unpack(raw)["count"] == 1


@pytest.mark.parametrize("href", [URL, "//duckduckgo.com/l/?uddg=" + quote(URL, safe="")])
def test_successful_search_retains_metadata_and_original_request_bounds(monkeypatch, href):
    calls = fake(monkeypatch, response(result(href) + result(URL + "2")), {URL: PAGE})
    data = unpack(search(1))
    assert calls == [("https://duckduckgo.com/html/?q=" + quote(QUERY), 10), (URL, 5)]
    assert set(data) == {"query", "count", "results"} and data["count"] == 1
    record = data["results"][0]
    assert record["page_content"] == TEXT
    metadata = record["metadata"]
    assert metadata["title"] == "Library" and metadata["url"] == URL
    assert metadata["source"] == "duckduckgo" and metadata["query"] == QUERY
    assert metadata["description"] == SUMMARY


@pytest.mark.parametrize("later", [TimeoutError(DETAILS), response(DETAILS, 503), response(None)])
def test_failed_page_keeps_the_original_snippet_and_marks_partial(monkeypatch, later):
    calls = fake(monkeypatch, response(result()), {URL: later})
    raw = search()
    data = unpack(raw)
    assert data["status"] == "partial" and data["count"] == 1
    assert data["results"][0]["page_content"] == SUMMARY
    assert DETAILS not in raw
    assert len(calls) == 2


def test_bad_result_does_not_mask_later_usable_records(monkeypatch):
    first = response('<div class="result">Unreadable</div>' + result())
    calls = fake(monkeypatch, first, {URL: PAGE})
    data = unpack(search())
    assert data["status"] == "partial" and data["count"] == 1
    assert data["results"][0]["metadata"]["url"] == URL and len(calls) == 2


def test_result_limit_is_not_refilled_from_later_items(monkeypatch):
    calls = fake(monkeypatch, response(result("") + result()))
    failure(search(1))
    assert len(calls) == 1


def test_legacy_aggregate_still_reads_the_document_list(monkeypatch):
    from mcp_tools.tools.search.source.web_search import web_search

    calls = fake(monkeypatch, response(result()), {URL: PAGE})
    (record,) = json.loads(web_search(QUERY, source="duckduckgo"))
    assert record["source"] == "duckduckgo" and record["title"] == "Library"
    assert record["url"] == URL and record["abstract"] == TEXT
    assert len(calls) == 2


@pytest.mark.parametrize(("query", "limit"), [("", 2), ("  ", 1), (None, 2), (QUERY, 0), (QUERY, -1), (QUERY, True)])
def test_invalid_input_makes_no_request(monkeypatch, query, limit):
    calls = fake(monkeypatch, response(result()), {URL: PAGE})
    failure(ddg.query_duckduckgo(query, limit))
    assert not calls


def test_public_snippet_and_legacy_shape(monkeypatch):
    fake(monkeypatch, response(result()), {URL: PAGE})
    content = unpack(search())["results"][0]
    assert content["metadata"]["snippet"] == SUMMARY
    fake(monkeypatch, response(result()), {URL: PAGE})
    (record,) = json.loads(ddg._duckduckgo_search(QUERY))
    assert set(record) == {"metadata", "page_content"}
    assert set(record["metadata"]) == {"title", "url", "source", "query", "description"}
    assert record["metadata"]["description"] == SUMMARY


def test_unusable_optional_page_is_not_claimed_as_a_complete_read(monkeypatch):
    calls = fake(monkeypatch, response(result()), {URL: response("<html>Maintenance</html>")})
    data = unpack(search())
    assert data["status"] == "partial"
    assert data["results"][0]["page_content"] == SUMMARY
    assert len(calls) == 2


def test_mixed_page_failures_keep_both_search_hits(monkeypatch):
    first = response(result() + result(URL + "/two", "Second"))
    calls = fake(monkeypatch, first, {URL: PAGE, URL + "/two": TimeoutError(DETAILS)})
    data = unpack(search())
    assert data["status"] == "partial" and data["count"] == 2
    assert {row["metadata"]["url"]: row["page_content"] for row in data["results"]} == {
        URL: TEXT,
        URL + "/two": SUMMARY,
    }
    assert sorted(calls[1:]) == [(URL, 5), (URL + "/two", 5)]


def test_marker_cannot_override_a_populated_page(monkeypatch):
    first = response('<div class="no-results__message">No results</div>' + result())
    fake(monkeypatch, first, {URL: PAGE})
    data = unpack(search())
    assert data["status"] == "partial" and data["count"] == 1
