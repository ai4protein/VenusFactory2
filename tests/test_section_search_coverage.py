"""Coverage follows each section through search, session persistence and writing."""
import asyncio
from types import SimpleNamespace

import pytest

from agent import session_store
from agent.graph.research import search, sub_report

FAIL = ("query_archive", {}, {"status": "error", "error": "private details"})
MISS = ("query_index", {}, {"count": 0, "results": []})
FOUND = ("query_periodical", {}, {"results": [{"title": "Edition"}]})
CONTEXT = (["Provided catalogue"], [])
OUTCOMES = {
    "offline": ([], [FAIL]),
    "nothing": ([], [MISS]),
    "mixed": ([], [MISS, FAIL]),
    "book": (["Edition"], [FOUND]),
    "prepared": CONTEXT,
    "unknown": ([], []),
    "limited": (["Edition"], [FAIL, FOUND]),
}


@pytest.mark.parametrize("language", ["en", "zh"])
@pytest.mark.parametrize(
    "queries,coverage,en,zh",
    [
        (["offline"], ["unavailable"], "unavailable", "不可用"),
        (["offline", "offline"], ["unavailable", "unavailable"], "unavailable", "不可用"),
        (["nothing"], ["empty"], "No search results", "没有检索结果"),
        (["unknown"], ["unavailable"], "unavailable", "不可用"),
        (["mixed"], ["partial"], "incomplete", "不完整"),
        (["limited"], ["partial"], "incomplete", "不完整"),
        (["offline", "nothing"], ["unavailable", "empty"], "incomplete", "不完整"),
        (["nothing", "offline"], ["empty", "unavailable"], "incomplete", "不完整"),
        (["book", "offline"], ["complete", "unavailable"], "incomplete", "不完整"),
        (["prepared"], ["context"], "supplied context", "提供的上下文"),
        (["book"], ["complete"], "[1] Edition", "[1] Edition"),
    ],
)
def test_coverage_reaches_prompt_and_references(language, queries, coverage, en, zh, monkeypatch):
    calls = []
    seen = []
    prompts = []

    async def read(query):
        seen.append(query)
        return OUTCOMES[query]

    def forbidden(*args, **kwargs):
        pytest.fail("unexpected search")

    async def capture(chain, args, **kwargs):
        prompts.append(args["search_results"])
        return "Summary"

    monkeypatch.setattr(search, "_run_section_search", forbidden)
    monkeypatch.setattr(sub_report, "_stream_chain", capture)
    monkeypatch.setattr(sub_report, "_parse_sub_report_short_title", lambda text, fallback_title: ("Section", text))
    ctx = SimpleNamespace(tool_history=calls, add_tool_call=lambda *args, **kw: calls.append(args))
    cfg = {"configurable": {"chains": {"research_search_runner": read, "pi_sub_report": object()}}}
    sections = [{"section_name": "A", "focus": "A", "search_queries": queries},
                {"section_name": "B", "focus": "B", "search_queries": ["nothing"]}]
    state = {"protein_context": ctx, "ui_lang": language, "research_idx": 0,
             "search_idx": 0, "research_sections": sections, "history": [],
             "current_search_coverage": ["stale"], "review_sub_reports": True}
    for _ in queries:
        state.update(asyncio.run(search.research_search_node(state, cfg)))
    assert seen == queries
    assert state["current_search_coverage"] == coverage
    stored = session_store.persistable_state({k: v for k, v in state.items() if k != "protein_context"})
    assert stored["current_search_coverage"] == coverage
    result = asyncio.run(sub_report.research_sub_report_node(stored, cfg))
    match = zh if language == "zh" else en
    assert match in prompts[0] and match in result["research_sub_reports"][0]
    assert "private details" not in prompts[0]
    if "book" in queries or "limited" in queries:
        assert "[1] Edition" in prompts[0]
    if "prepared" in queries:
        assert "Provided catalogue" in prompts[0]
    assert not result["current_search_coverage"]
    assert result["status"] == "waiting_for_sub_report_review"
    state.update(result)
    state.update(asyncio.run(search.research_search_node(state, cfg)))
    assert state["current_search_coverage"] == ["empty"]
    result = asyncio.run(sub_report.research_sub_report_node(state, cfg))
    assert not result["current_search_coverage"]
    assert ("没有检索结果" if language == "zh" else "No search results") in prompts[1]
    assert "Edition" not in prompts[1]
