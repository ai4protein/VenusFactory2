"""Independent provider receipts, one reference per work, even after restoration."""
import asyncio
import json
import sys
from types import ModuleType, SimpleNamespace

import pytest

from agent import session_store
from agent.graph import pi_retrieval
from agent.graph.research import search, sub_report

INDEX = "query_pubmed"
CATALOG = "query_semantic_scholar"
WEB = "query_web"
URL = "https://example.invalid/"
DOI = "10.1010/Catalog"
A = {"title": "First", "url": URL + "a"}
B = {"title": "Next", "url": URL + "b"}
C = {"title": "Final", "url": URL + "c"}


def run(monkeypatch, batches, *, restored=False, start=None, runner=None):
    def tool(name):
        def invoke(args):
            batch = batches[int(args["query"])]
            return {"results": batch.get(name, [])}

        return SimpleNamespace(name=name, invoke=invoke)

    module = ModuleType("mcp_tools.tools.tools_agent_hub")
    module.get_tools = lambda: [tool(k) for k in (INDEX, CATALOG, WEB)]
    monkeypatch.setitem(sys.modules, module.__name__, module)
    monkeypatch.setattr(pi_retrieval, "_pi_database_fallback", lambda *a: ["Local context"])
    monkeypatch.setattr(search, "AGENT_CHAT_MAX_TOOL_CALLS", 99)
    calls = []
    ctx = SimpleNamespace(tool_history=calls, add_tool_call=lambda *a, **kw: calls.append(a))
    cfg = {"configurable": {"chains": {"research_search_runner": runner}}}
    queries = list(map(str, range(len(batches))))
    state = {"ui_lang": "en", "research_idx": 0, "search_idx": 0, "history": [],
             "research_sections": [{"section_name": "Part", "focus": "A", "search_queries": queries}]}
    if start:
        state.update(start)
    for idx in range(state["search_idx"], len(queries)):
        state["protein_context"] = ctx
        state.update(asyncio.run(search.research_search_node(state, cfg)))
        assert state["search_idx"] == idx + 1
        del state["protein_context"]
        if restored:
            state = json.loads(json.dumps(session_store.persistable_state(state)))
    return state, calls


@pytest.mark.parametrize("restored", [True, False])
@pytest.mark.parametrize("source", [INDEX, CATALOG, WEB])
def test_sources_retain_both_receipts_and_one_reference(monkeypatch, restored, source):
    state, calls = run(monkeypatch, [{INDEX: [A]}, {source: [{**A, "title": "Duplicate"}]}],
                       restored=restored)
    assert state["current_search_results"] == [f"[First]({URL}a)"]
    assert state["current_search_coverage"] == ["complete", "complete"]
    assert len(calls) == 8 and "Duplicate" in str(calls)
    assert [c[3]["merged_hits"] for c in calls if c[1] == "research_search"] == [1, 1]


@pytest.mark.parametrize("restored", [True, False])
@pytest.mark.parametrize("a,b", [
    ({"doi": DOI}, {"doi": " DOI:10.1010/catalog "}),
    ({"metadata": {"pmid": "00123"}}, {"pmid": 123}),
    ({"metadata": {"doi": DOI}}, {"doi": "https://doi.org/" + DOI}),
])
def test_different_links_share_a_bibliographic_identity(monkeypatch, restored, a, b):
    state, _ = run(monkeypatch, [{INDEX: [{**A, **a}]}, {CATALOG: [{**B, **b}], WEB: [C]}],
                   restored=restored)
    assert state["current_search_results"] == [f"[First]({URL}a)", f"[Final]({URL}c)"]


@pytest.mark.parametrize("split", [True, False])
def test_late_link_bridges_earlier_queries_and_all_aliases_survive(monkeypatch, split):
    row = {**B, "pmid": 117}
    bridge = {**C, "doi": DOI, "pmid": 117}
    batches = [{INDEX: [{**A, "doi": DOI}]}]
    batches += [{INDEX: [row]}, {CATALOG: [bridge]}] if split else [{INDEX: [row], CATALOG: [bridge]}]
    batches += [{WEB: [C, B]}, {INDEX: [{"title": "Companion", "pmid": 118}]}]
    state, _ = run(monkeypatch, batches, restored=True)
    assert state["current_search_results"] == [f"[First]({URL}a)", "Companion"]
    rendered = sub_report._section_references(state["current_search_results"],
                                              state["current_search_coverage"], "en")
    assert "[1] [First]" in rendered and "[2] Companion" in rendered and "[3]" not in rendered
    assert len(state["current_search_identities"]) == 2
    assert "First" not in str(state["current_search_identities"])


@pytest.mark.parametrize("marker", [{"pmid": "unknown"}, {"doi": "n/a"}, {}, {"pmid": "000"}])
def test_shared_titles_only_are_not_identifiers(monkeypatch, marker):
    state, _ = run(monkeypatch, [{INDEX: [{**A, **marker}]},
                                {INDEX: [{**B, **marker, "title": "First"}]}], restored=True)
    assert state["current_search_results"] == [f"[First]({URL}a)", f"[First]({URL}b)"]


def test_supplied_context_is_neither_linked_nor_parsed(monkeypatch):
    async def injected(query):
        return [f"[Brief]({URL}a)"], []

    state, calls = run(monkeypatch, [{}, {}], restored=True, runner=injected)
    assert state["current_search_results"] == [f"[Brief]({URL}a)"] * 2
    assert state["current_search_coverage"] == ["context", "context"] and len(calls) == 2
    assert state["current_search_identities"] == [[], []]


@pytest.mark.parametrize("identities", [None, [], [[]], ["malformed"], [[{}]], [["not-an-id"]]])
def test_old_and_incomplete_checkpoints_do_not_erase_context(monkeypatch, identities):
    start = {"search_idx": 1, "current_search_results": ["Unindexed notes"],
             "current_search_coverage": ["context"]}
    if identities is not None:
        start["current_search_identities"] = identities
    state, _ = run(monkeypatch, [{}, {INDEX: [A]}, {WEB: [A]}], restored=True, start=start)
    assert state["current_search_results"] == ["Unindexed notes", f"[First]({URL}a)"]
    assert state["current_search_identities"][0] == []


def test_section_advance_and_review_clear_the_index(monkeypatch):
    state, _ = run(monkeypatch, [{INDEX: [A]}, {WEB: [B]}], restored=True)
    assert len(state["current_search_identities"]) == 2

    async def emit(*args, **kwargs):
        return "Text"

    monkeypatch.setattr(sub_report, "_stream_chain", emit)
    monkeypatch.setattr(sub_report, "_parse_sub_report_short_title", lambda *a, **kw: ("Brief", "Text"))
    cfg = {"configurable": {"chains": {"pi_sub_report": object()}}}
    for review in (False, True):
        result = asyncio.run(sub_report.research_sub_report_node(dict(state, review_sub_reports=review), cfg))
        assert result["current_search_identities"] == []
        assert result["current_search_coverage"] == []
        assert result["current_search_results"] == []
