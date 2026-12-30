"""Only inert records and local tools. No use of an external service."""

import concurrent.futures as futures
import sys
from contextvars import ContextVar
from types import ModuleType, SimpleNamespace

import pytest

from agent.graph import pi_retrieval as pi
from agent.graph.search_results import search_outcome

SOURCES = ("query_pubmed", "query_semantic_scholar", "query_web")
MORE = ("query_arxiv", "query_biorxiv", "query_github", "query_hugging_face")
EMPTY = {"status": "success", "content": {"count": 0, "results": []}}
HIT = {"results": [{"title": "Historical archive", "url": "https://example.invalid/source"}]}
SECRET = "private request details"


def tools(monkeypatch, replies):
    seen = []
    standby = []

    def provider(name, reply):
        def invoke(params):
            seen.append(name)
            if isinstance(reply, Exception):
                raise reply
            return reply() if callable(reply) else reply

        return SimpleNamespace(name=name, invoke=invoke)

    def fallback(query, registry):
        standby.append(query)
        return ["Standby catalogue"]

    name = "mcp_tools.tools.tools_agent_hub"
    hub = ModuleType(name)
    hub.get_tools = lambda: [provider(n, v) for n, v in replies.items()]
    monkeypatch.setitem(sys.modules, name, hub)
    monkeypatch.setattr(pi, "_pi_database_fallback", fallback)
    return seen, standby


def run(which):
    if which == "report":
        return pi._fetch_search_for_pi_report("catalogue", 3)
    return pi._run_section_search("catalogue", 3, which)


def plan(which):
    if which == "lite":
        return SOURCES
    return SOURCES + (MORE if which == "report" else MORE[:2])


@pytest.mark.parametrize("which", ["lite", "full", "report"])
@pytest.mark.parametrize(
    "problem",
    [
        "missing",
        PermissionError(SECRET),
        RuntimeError(SECRET),
        {"success": False},
        {"status": "failed"},
        {"results": "bad"},
        {"status": "success", "content": {"results": [{"error": "unavailable"}]}},
        {"status": "success", "content": {"results": [{}]}},
        {"count": 1, "results": []},
    ],
)
def test_no_standby_when_any_source_is_unavailable(which, problem, monkeypatch):
    replies = dict.fromkeys(plan(which), EMPTY)
    if problem == "missing":
        del replies[SOURCES[0]]
    else:
        replies[SOURCES[0]] = problem
    seen, standby = tools(monkeypatch, replies)
    content, log = run(which)
    assert not standby
    assert set(seen) == set(replies)
    assert sorted(entry[0] for entry in log) == sorted(plan(which))
    assert SECRET not in str(log)
    if which == "report":
        assert "incomplete" in content.lower()
    else:
        assert not content


@pytest.mark.parametrize("which", ["lite", "full", "report"])
def test_only_verified_empty_searches_use_the_existing_standby(which, monkeypatch):
    seen, standby = tools(monkeypatch, dict.fromkeys(plan(which), EMPTY))
    content, log = run(which)
    assert set(seen) == set(plan(which))
    assert standby == ["catalogue"]
    assert "Standby catalogue" in str(content)
    assert sum(entry[0] == "__db_fallback__" for entry in log) == 1


@pytest.mark.parametrize("which", ["lite", "full", "report"])
def test_partial_provider_error_keeps_other_citations_and_private_exception_text_out(which, monkeypatch):
    replies = dict.fromkeys(plan(which), EMPTY)
    replies[SOURCES[0]] = HIT
    replies[SOURCES[1]] = RuntimeError(SECRET)
    _, standby = tools(monkeypatch, replies)
    content, log = run(which)
    assert "Historical archive" in str(content)
    assert not standby
    assert len(log) == len(replies)
    assert SECRET not in str(log)
    assert not search_outcome(next(raw for name, _, raw in log if name == SOURCES[1])).ok


@pytest.mark.parametrize("which", ["lite", "full", "report"])
def test_deadline_retains_completed_citations_and_marks_missing_sources(which, monkeypatch):
    replies = dict.fromkeys(plan(which), EMPTY)
    replies[SOURCES[0]] = HIT
    _, standby = tools(monkeypatch, replies)
    finished = futures.Future()
    pending = []
    shutdown = []

    class ControlledPool:
        def __init__(self, max_workers):
            assert 0 < max_workers <= 6

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            self.shutdown()

        def submit(self, fn, *args):
            if not finished.done():
                finished.set_result(fn(*args))
                return finished
            task = futures.Future()
            pending.append(task)
            return task

        def shutdown(self, wait=True, *, cancel_futures=False):
            shutdown.append(wait)
            if cancel_futures:
                for task in pending:
                    task.cancel()

    def after_one(tasks, timeout):
        assert timeout == 120
        yield finished
        raise futures.TimeoutError()

    monkeypatch.setattr(futures, "ThreadPoolExecutor", ControlledPool)
    monkeypatch.setattr(futures, "as_completed", after_one)
    content, log = run(which)
    assert "Historical archive" in str(content)
    assert not standby
    assert shutdown == [False] and all(t.cancelled() for t in pending)
    assert len(log) == len(replies)
    assert sum(search_outcome(raw).ok for _, _, raw in log) == 1
    assert all("Timeout" in raw for name, _, raw in log if name != SOURCES[0])


def test_threads_receive_request_scope(monkeypatch):
    scope = ContextVar("request_scope", default=None)
    token = scope.set("local-only")
    try:

        def restricted_source():
            if scope.get() != "local-only":
                raise PermissionError("missing scope")
            return HIT

        _, standby = tools(monkeypatch, dict.fromkeys(SOURCES, restricted_source))
        entries, log = run("lite")
        assert "Historical archive" in str(entries)
        assert len(entries) == 1 and not standby
        assert all(search_outcome(raw).ok for _, _, raw in log)
    finally:
        scope.reset(token)


@pytest.mark.parametrize("which", ["lite", "full", "report"])
def test_same_url_across_groups_is_displayed_once_and_all_sources_still_logged(which, monkeypatch):
    replies = dict.fromkeys(plan(which), HIT)
    _, standby = tools(monkeypatch, replies)
    answer, log = run(which)
    assert str(answer).count("https://example.invalid/source") == 1
    assert {n for n, _, _ in log} == set(replies)
    assert all(search_outcome(raw).items for _, _, raw in log)
    assert not standby


@pytest.mark.parametrize("which", ["lite", "full", "report"])
def test_distinct_long_links_and_numeric_ids_do_not_merge_or_lose_other_sources(which, monkeypatch):
    prefix = "https://example.invalid/" + "q" * 154
    replies = dict.fromkeys(plan(which), EMPTY)
    replies[SOURCES[0]] = {
        "results": [
            {"title": "First", "url": prefix + "1"},
            {"title": "Second", "url": prefix + "2"},
            {"title": "Third", "pmid": 123, "abstract": {"text": "bad format"}},
        ]
    }
    replies[SOURCES[2]] = {"results": [{"title": "Fourth", "link": "https://example.invalid/4"}]}
    _, standby = tools(monkeypatch, replies)
    answer, _ = run(which)
    text = str(answer)
    assert all(word in text for word in ("First", "Second", "Third", "Fourth", "https://example.invalid/4"))
    assert not standby


@pytest.mark.parametrize(
    "problem",
    [
        {"status": "denied", "results": []},
        {"status": "timeout", "results": []},
        {"status": "cancelled", "references": []},
        {"success": "false", "results": []},
        {"success": 0, "papers": []},
        {"status": "partial", "results": []},
        {"status": "success", "content": {"count": 0, "results": [], "papers": "bad"}},
        {"status": "success", "content": {"results": [{"status": "error"}]}},
    ],
)
def test_unusable_response_is_not_a_confirmed_empty_request(problem, monkeypatch):
    replies = dict.fromkeys(SOURCES, EMPTY)
    replies[SOURCES[0]] = problem
    _, standby = tools(monkeypatch, replies)
    answer, log = run("lite")
    assert not answer and not standby
    assert not search_outcome(next(raw for name, _, raw in log if name == SOURCES[0])).ok


def test_visible_content_from_two_sources_does_not_drop_distinct_bounded_hits(monkeypatch):
    records = [{"title": str(i), "url": f"https://example.invalid/{i}"} for i in range(3)]
    replies = dict.fromkeys(SOURCES, EMPTY)
    replies[SOURCES[0]] = {"results": records}
    replies[SOURCES[2]] = {"results": records[1:]}
    tools(monkeypatch, replies)
    entries, _ = pi._run_section_search("catalogue", 1, "lite")
    assert len(entries) == 3
    assert all(str(entries).count(rec["url"]) == 1 for rec in records)


def test_empty_input_does_not_start_a_provider(monkeypatch):
    calls, standby = tools(monkeypatch, dict.fromkeys(SOURCES, HIT))
    assert pi._run_section_search("   ") == ([], [])
    assert pi._fetch_search_for_pi_report("") == ("", [])
    assert not calls and not standby


@pytest.mark.parametrize("language", ["en", "zh"])
def test_search_history_separates_partial_results_standby_and_supplied_context(language):
    from agent.graph.research.search import _summarize_query_results as caption

    failed = ("query_site", {}, {"success": False, "error": "unavailable"})
    empty = ("query_index", {}, EMPTY)
    received = ("query_archive", {}, HIT)
    fallback = ("__db_fallback__", {}, {"sections_added": 1})
    partial = caption("books", ["row"], [received, failed], language)
    restricted = caption("books", [{"source": "permitted_task_metadata"}], [], language)
    unavailable = caption("books", [], [failed], language)
    mixed = caption("books", [], [empty, failed], language)
    normal = caption("books", [], [empty], language)
    with_standby = caption("books", ["context"], [empty, fallback], language)
    assert ("部分" if language == "zh" else "partial") in partial.lower()
    assert "archive" in partial and "site" not in partial
    assert ("上下文" if language == "zh" else "context") in restricted.lower()
    assert ("数据库" if language == "zh" else "database") in with_standby.lower()
    assert len({mixed, normal, unavailable}) == 3
    assert ("部分" if language == "zh" else "partial") in mixed.lower()
    assert "site" not in mixed


@pytest.mark.parametrize("language", ["en", "zh"])
@pytest.mark.parametrize("budget", [0, 1, 24])
def test_limit_does_not_leave_a_running_status(language, budget, monkeypatch):
    import asyncio

    from agent.graph.research import search

    monkeypatch.setattr(search, "AGENT_CHAT_MAX_TOOL_CALLS", budget)
    context = SimpleNamespace(tool_history=[{}] * budget)
    prior = {"role": "user", "content": "archive"}
    state = {
        "protein_context": context,
        "research_idx": 0,
        "search_idx": 0,
        "research_sections": [{"section_name": "Review", "search_queries": ["catalogue"]}],
        "history": [prior],
        "ui_lang": language,
    }
    begin = asyncio.run(search.research_search_start_node(state, {}))
    assert begin.get("history", [prior]) == [prior]
    state["history"].append({"phase": "research_search", "content": "pending"})
    result = asyncio.run(search.research_search_node(state, {}))
    assert result["status"] == "research_steps_done"
    assert result["history"] == [prior]
    assert len(state["history"]) == 2


@pytest.mark.parametrize("which", ["lite", "full", "report"])
@pytest.mark.parametrize(
    "identifier",
    [
        ({"doi": "10.0000/catalog.1"}, {"doi": "10.0000/Catalog.1"}),
        ({"pmid": 123}, {"pmid": "123"}),
    ],
)
def test_complete_bibliographic_id_matches_different_provider_links(which, identifier, monkeypatch):
    left, right = identifier
    a = {"title": "Printed edition", "url": "https://example.invalid/printed", **left}
    b = {"title": "Online edition", "url": "https://example.invalid/online", **right}
    replies = dict.fromkeys(plan(which), EMPTY)
    replies[SOURCES[0]] = {"results": [a]}
    replies[SOURCES[1]] = {"results": [b]}
    tools(monkeypatch, replies)
    answer, log = run(which)
    assert "Printed edition" in str(answer) and "Online edition" not in str(answer)
    assert sum(bool(search_outcome(raw).items) for _, _, raw in log) == 2


@pytest.mark.parametrize("identifier", [{"doi": "unavailable"}, {"pmid": 0}, {"pmid": "unknown"}])
def test_placeholder_identifiers_do_not_collapse_distinct_records(identifier, monkeypatch):
    replies = dict.fromkeys(SOURCES, EMPTY)
    replies[SOURCES[0]] = {"results": [{"title": "Part 1", **identifier}, {"title": "Part 2", **identifier}]}
    tools(monkeypatch, replies)
    entries, _ = run("lite")
    assert len(entries) == 2


def test_a_malformed_title_cannot_discard_another_article(monkeypatch):
    replies = dict.fromkeys(SOURCES, EMPTY)
    replies[SOURCES[0]] = HIT
    replies[SOURCES[1]] = {"results": [{"title": 17, "url": "https://example.invalid/other"}]}
    tools(monkeypatch, replies)
    entries, _ = run("lite")
    assert "Historical archive" in str(entries)
    assert "https://example.invalid/other" in str(entries)


def test_invalid_later_source_cannot_override_an_earlier_provider(monkeypatch):
    replies = dict.fromkeys(SOURCES, EMPTY)
    replies[SOURCES[0]] = HIT
    replies[SOURCES[1]] = {"success": False, "results": [{"title": "Stale"}]}
    _, standby = tools(monkeypatch, replies)
    entries, _ = run("lite")
    assert "Stale" not in str(entries)
    assert "Historical archive" in str(entries)
    assert not standby


def test_in_flight_thread_cannot_mutate_returned_citations(monkeypatch):
    import threading

    started = threading.Event()
    release = threading.Event()
    finished = threading.Event()

    def delayed():
        started.set()
        try:
            assert release.wait(5)
            return {"results": [{"title": "Too late"}]}
        finally:
            finished.set()

    replies = dict(zip(SOURCES, (HIT, delayed, EMPTY), strict=True))
    _, standby = tools(monkeypatch, replies)
    iterator = futures.as_completed

    def cutoff(tasks, timeout):
        assert timeout == 120
        assert started.wait(5)
        for f in iterator(tasks, timeout=5):
            if tasks[f][0] == SOURCES[1]:
                raise AssertionError("collector waited for the incomplete request")
            yield f
            if tasks[f][0] == SOURCES[0]:
                break
        raise futures.TimeoutError()

    monkeypatch.setattr(futures, "as_completed", cutoff)
    try:
        entries, logs = run("lite")
        assert "Historical archive" in str(entries) and not finished.is_set()
        assert not standby
        saved = repr((entries, logs))
        assert "Timeout" in next(raw for name, _, raw in logs if name == SOURCES[1])
    finally:
        release.set()
    assert finished.wait(5)
    assert repr((entries, logs)) == saved and "Too late" not in saved


@pytest.mark.parametrize("which", ["lite", "full", "report"])
@pytest.mark.parametrize("items", [[], HIT["results"]])
@pytest.mark.parametrize("reverse", [False, True])
def test_partial_web_coverage_never_enables_standby(which, items, reverse, monkeypatch):
    from agent.graph.research.search import _summarize_query_results

    attempts = [{"provider": "site-a", "status": "unavailable"},
                {"provider": "site-b", "status": "completed" if items else "empty"}]
    replies = dict.fromkeys(plan(which), EMPTY)
    replies["query_web"] = {
        "status": "success",
        "content": {"count": len(items), "results": items, "attempts": attempts[::-1] if reverse else attempts},
    }
    _, standby = tools(monkeypatch, replies)
    answer, log = run(which)
    assert not standby
    assert ("Historical archive" in str(answer)) == bool(items)
    assert not search_outcome(next(raw for name, _, raw in log if name == "query_web")).ok
    if which == "report":
        assert bool(items) or "incomplete" in answer.lower()
    else:
        assert "Partial" in _summarize_query_results("catalogue", answer, log, "en")
        assert "\u90e8\u5206" in _summarize_query_results("catalogue", answer, log, "zh")


@pytest.mark.parametrize("which", ["lite", "full", "report"])
@pytest.mark.parametrize("last", [True, False])
def test_visible_publication_can_be_linked_by_a_later_identifier(which, last, monkeypatch):
    rows = [
        {"title": "Original", "url": "https://example.invalid/1"},
        {"title": "Same DOI", "doi": "10.1234/print", "url": "https://example.invalid/2"},
    ]
    bridge = {"title": "Bridge", "url": "https://example.invalid/1", "doi": "10.1234/PRINT"}
    rows.insert(2 if last else 1, bridge)
    rows.append({"title": "Next unique article", "url": "https://example.invalid/3"})
    replies = dict.fromkeys(plan(which), EMPTY)
    replies[SOURCES[0]] = {"results": rows}
    tools(monkeypatch, replies)
    answer, log = run(which)
    assert "Original" in str(answer) and "Next unique article" in str(answer)
    assert "Bridge" not in str(answer) and "Same DOI" not in str(answer)
    assert len(search_outcome(next(raw for name, _, raw in log if name == SOURCES[0])).items) == 4


@pytest.mark.parametrize("which", ["lite", "full", "report"])
def test_id_only_items_are_labelled_with_their_identifiers(which, monkeypatch):
    replies = dict.fromkeys(plan(which), EMPTY)
    replies[SOURCES[0]] = {"results": [{"pmid": 123}, {"metadata": {"doi": "10.1000/example"}}]}
    tools(monkeypatch, replies)
    answer, _ = run(which)
    assert "PMID 123" in str(answer) and "10.1000/example" in str(answer)
    assert "No title" not in str(answer)


def test_unique_numbering_and_coverage_in_legacy_report(monkeypatch):
    import re

    replies = dict.fromkeys(plan("report"), EMPTY)
    replies[SOURCES[0]] = HIT
    replies[SOURCES[1]] = PermissionError("hidden")
    replies[SOURCES[2]] = {"results": [{"title": "Web", "url": "https://example.invalid/2"}]}
    replies["query_github"] = {"datasets": [{"title": "Archive", "url": "https://example.invalid/3"}]}
    _, standby = tools(monkeypatch, replies)
    answer, _ = run("report")
    assert not standby
    assert "incomplete" in answer.lower() and "hidden" not in answer
    assert re.findall(r"^\[(\d+)\] ", answer, flags=re.MULTILINE) == ["1", "2", "3"]
