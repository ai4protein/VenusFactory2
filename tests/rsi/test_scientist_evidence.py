import pytest

from agent.graph.research import search


class Context:
    tool_history = []

    def add_tool_call(self, *args, **kwargs):
        pass


def state():
    return {
        "protein_context": Context(),
        "research_idx": 0,
        "search_idx": 0,
        "research_sections": [{"section_name": "Task", "search_queries": ["protein task"]}],
        "history": [],
        "ui_lang": "en",
    }


@pytest.mark.asyncio
async def test_injected_evidence_never_uses_global_search(monkeypatch):
    def forbidden(*args):
        raise AssertionError("global tool escaped restricted scope")

    monkeypatch.setattr(search, "_run_section_search", forbidden)
    calls = []

    async def evidence(query):
        calls.append(query)
        return ([{"source": "frozen task"}], [])

    result = await search.research_search_node(
        state(), {"configurable": {"chains": {"research_search_runner": evidence}}}
    )
    assert calls == ["protein task"] and result["current_search_results"] == [{"source": "frozen task"}]


@pytest.mark.asyncio
async def test_failed_restricted_evidence_has_no_global_fallback(monkeypatch):
    def forbidden(*args):
        raise AssertionError("global fallback escaped")

    monkeypatch.setattr(search, "_run_section_search", forbidden)

    async def broken(query):
        raise RuntimeError("restricted source unavailable")

    with pytest.raises(RuntimeError, match="restricted source unavailable"):
        await search.research_search_node(state(), {"configurable": {"chains": {"research_search_runner": broken}}})


def test_typed_mcp_arguments_remove_graph_context_fields():
    from langchain_core.tools import StructuredTool

    from agent.rsi.engine.scientist_runtime import argument_model

    tool = StructuredTool(
        name="inspect",
        description="Inspect task",
        args_schema=argument_model("Inspect", {"type": "object", "properties": {}}),
        func=lambda **kwargs: kwargs,
    )
    assert tool.invoke({"files": [], "last_sequence": None}) == {}
    schema = argument_model("Source", {"properties": {"source_code": {"type": "string"}}, "required": ["source_code"]})
    assert schema(source_code="actual source", files=[]).model_dump() == {"source_code": "actual source"}


@pytest.mark.parametrize("lang", ["en", "zh"])
def test_structured_search_summary_distinguishes_empty_error_and_hits(lang):
    logs = [
        ("query_pubmed", {}, '{"status":"error","error":{"message":"results unavailable"}}'),
        ("query_arxiv", {}, '{"status":"success","content":{"count":0,"results":[]}}'),
        ("query_archive", {}, '{"status":"success","content":{"papers":[{"title":"No results in 1900"}]}}'),
        ("query_archive", {}, {"results": ["duplicate"]}),
    ]
    text = search._summarize_query_results("catalogue", ["one"], logs, lang)
    assert text.count("archive") == 1
    assert "pubmed" not in text and "arxiv" not in text
    empty = search._summarize_query_results("catalogue", [], logs[1:2], lang)
    failed = search._summarize_query_results("catalogue", [], logs[:1], lang)
    assert empty != failed
    assert search._summarize_query_results("catalogue", [], [], lang) == failed
    assert search._summarize_query_results("catalogue", ["provided"], [], lang) != failed
    assert "pubmed" not in failed and "arxiv" not in empty


@pytest.mark.asyncio
async def test_research_timeline_and_receipt_use_structured_status(monkeypatch):
    def forbidden(*args):
        raise AssertionError("unexpected global search")

    monkeypatch.setattr(search, "_run_section_search", forbidden)
    records = [
        ("query_index", {}, '{"status":"success","content":"{\\"count\\":0,\\"results\\":[]}"}'),
        ("query_library", {}, '{"status":"error","error":{"message":"no results"}}'),
    ]

    async def restricted(query):
        return [], records

    current = state()
    current["history"] = [{"role": "assistant", "phase": "research_search", "content": "pending"}]
    calls = []
    current["protein_context"].add_tool_call = lambda *args, **kw: calls.append(args)
    config = {"configurable": {"chains": {"research_search_runner": restricted}}}
    result = await search.research_search_node(current, config)
    assert calls[0][3] == {
        "success": True,
        "merged_hits": 0,
        "tools": [{"tool": "query_index", "ok": True}, {"tool": "query_library", "ok": False}],
    }
    assert [call[3] for call in calls[1:]] == [x[2] for x in records]
    assert [step["phase"] for step in result["history"]] == ["research_section", "research_search_done"]
    calls.clear()
    records.pop(0)
    await search.research_search_node(current, config)
    assert calls[0][3]["success"] is False
