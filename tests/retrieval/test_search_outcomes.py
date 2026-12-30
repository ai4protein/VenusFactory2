"""Offline evidence reporting for search tool responses."""
import json

import pytest

from agent.graph.search_results import _extract_deepsearch_data, search_outcome


@pytest.mark.parametrize("field", ["references", "results", "papers", "datasets"])
@pytest.mark.parametrize("encoded", [False, True])
def test_records_inside_query_response(field, encoded):
    rows = [{"title": "No results in a historical catalogue"}]
    inner = {field: json.dumps(rows) if encoded else rows}
    outer = {"status": "success", "content": json.dumps(inner) if encoded else inner}
    assert _extract_deepsearch_data(outer) == inner
    assert search_outcome(outer) == (True, rows)
    assert search_outcome(json.dumps(outer)) == (True, rows)
    assert search_outcome(inner) == (True, rows)


@pytest.mark.parametrize("raw", [
    '{"success":false,"results":[{"title":"Never cite"}]}',
    '{"status":"error","error":{"message":"results unavailable"}}',
    {"status": "success", "content": {"success": False, "results": ["text"]}},
    {"status": "success", "content": '{"status":"error","results":[1]}'},
    {"status": "success", "content": "invalid json"},
    {"status": "success", "content": "[]"},
    {"status": "success", "content": {"count": 2, "results": []}},
    {"success": False, "status": "success", "content": {"results": ["old"]}},
    "results", "", None, '{"nested":', [], {"results": "not a list"},
])
def test_failure_is_never_evidence(raw):
    assert search_outcome(raw) == (False, [])


@pytest.mark.parametrize("raw", [
    {"references": []},
    {"papers": "[]"},
    {"status": "success", "content": '{"count":0,"results":[]}'},
    {"results": [None, {}, "", "   ", {"error": "bad"}]},
    {"sections_added": 1},
])
def test_success_without_citable_records(raw):
    assert search_outcome(raw) == (True, [])


def test_no_change_to_caller_records():
    data = {"results": [None, "article", {"url": "item"}, {"success": False}]}
    original = json.dumps(data)
    assert search_outcome(data) == (True, ["article", {"url": "item"}])
    assert json.dumps(data) == original


@pytest.mark.parametrize("obj", [
    {"count": 0, "results": [{"title": "Stale record"}]},
    {"count": "0", "references": ["stray"]},
    {"count": 1, "papers": [{"warning": "no title"}]},
    {"status": "success", "content": {"count": 0, "datasets": [{"url": "stale"}]}},
])
def test_conflicting_or_unsupported_rows_do_not_generate_citations(obj):
    assert search_outcome(obj) == (False, [])


def test_warning_in_place_of_a_record_and_no_count():
    assert not search_outcome({"papers": [{"warning": "no matches"}]}).items
    assert search_outcome({"papers": [{"warning": "archived", "title": "An index"}]}).items


@pytest.mark.parametrize("n", [-1, "-1", 0, "00", 1, "1", "n/a", True, -0.5])
def test_count_must_allow_the_returned_rows(n):
    rows = [{"url": "first"}, {"url": "second"}]
    assert search_outcome({"count": n, "results": rows}) == (False, [])


def test_source_count_can_cover_more_than_one_page():
    rows = [{"url": "first"}, {"url": "second"}]
    assert search_outcome({"count": "70", "results": rows}) == (True, rows)


def test_nested_web_record_has_a_readable_title_without_overwriting_outer_fields():
    item = {"page_content": "excerpt", "metadata": {"title": "Archive", "url": "link", "other": "ignored"}}
    copy = json.dumps(item)
    response = search_outcome({"results": [item, {"title": "Existing", **item}]})
    assert response.ok and len(response.items) == 2
    first, second = response.items
    assert first["title"] == "Archive" and first["url"] == "link"
    assert second["title"] == "Existing" and second["url"] == "link"
    assert "other" not in first
    assert copy == json.dumps(item)
    assert not search_outcome({"results": [{"metadata": {"success": False, "title": "No"}}]}).items
