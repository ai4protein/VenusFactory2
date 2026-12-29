"""PI per-section search nodes (one query per invocation)."""
from __future__ import annotations

import asyncio

from langchain_core.runnables import RunnableConfig

from agent.chat_agent_utils import AGENT_CHAT_MAX_TOOL_CALLS
from agent.graph.common.lang import _resolve_ui_lang
from agent.graph.pi_retrieval import _run_section_search
from agent.graph.search_results import search_outcome
from agent.graph.section_evidence import merge_section
from agent.graph.state import AgentState


def _coverage(hits: int, outcomes: list) -> str:
    """Describe a search separately from whether any provider answered."""
    if not outcomes:
        return "context" if hits else "unavailable"
    if all(result.ok for _, result in outcomes):
        return "complete" if hits else "empty"
    if hits or any(result.ok for _, result in outcomes):
        return "partial"
    return "unavailable"


def _summarize_query_results(
    query: str,
    search_results_list: list,
    search_logged: list,
    ui_lang: str,
) -> str:
    """One compact history line for a multi-source query (no per-tool spam)."""
    q = (query or "").strip()
    q = q[:72] + "…" if len(q) > 72 else (q or "…")
    zh = ui_lang == "zh"
    hits = len(search_results_list or [])
    outcomes = [(name, search_outcome(raw)) for name, _, raw in (search_logged or [])]
    status = _coverage(hits, outcomes)
    if status == "context":
        # A restricted runner may supply a task card without searching for articles.
        if zh:
            return f"已收到 **{q}** 的上下文。"
        return f"Received the supplied context for **{q}**."
    if status == "unavailable":
        if zh:
            return f"检索未完成。请稍后重试 **{q}**。"
        return f"Search unavailable. Please retry **{q}** later."

    partial = status == "partial"
    names = []
    for name, result in outcomes:
        if name == "__db_fallback__" and result.ok:
            short = "数据库" if zh else "database"
        elif result.items:
            short = (name or "").removeprefix("query_")
        else:
            continue
        if short and short not in names:
            names.append(short)
    sources = " · ".join(names)
    if zh:
        title = "部分来源不可用" if partial else "检索完成"
        suffix = f"（{sources}）" if hits and sources else ""
        return f"🔎 {title}，**{q}** 共找到 {hits} 条记录{suffix}。"
    title = "Partial search" if partial else "Search complete"
    suffix = f" ({sources})" if hits and sources else ""
    unit = "record" if hits == 1 else "records"
    return f"🔎 {title} for **{q}**. Found {hits} {unit}{suffix}."


async def research_search_start_node(state: AgentState, config: RunnableConfig):
    """Announce the upcoming parallel deep-research call to the chat UI."""
    research_idx = state.get("research_idx", 0)
    search_idx = state.get("search_idx", 0)
    sections = state.get("research_sections", [])
    history = list(state.get("history", []))
    ui_lang = _resolve_ui_lang(state)
    calls = getattr(state.get("protein_context"), "tool_history", ())
    if research_idx >= len(sections) or len(calls) >= AGENT_CHAT_MAX_TOOL_CALLS:
        return {"status": "research_steps_done"}
    section = sections[research_idx]
    queries = section.get("search_queries", [])
    if search_idx >= len(queries):
        return {}
    sq = (queries[search_idx] or "").strip()[:80]
    if sq and len(sq) == 80:
        sq = sq + "…"

    # Keep the announcement short — detailed per-tool chatter was drowning
    # the eventual sub-report in the timeline.
    if ui_lang == "zh":
        content = f"🔍 **Principal Investigator** 正在检索：**{sq or '…'}**"
    else:
        content = f"🔍 **Principal Investigator** is searching: **{sq or '…'}**"
    history.append({
        "role": "assistant",
        "content": content,
        "role_id": "principal_investigator",
        "phase": "research_search",
        "kind": "status",
    })
    return {"history": history}


async def research_search_node(state: AgentState, config: RunnableConfig):
    """PI phase 2a: Process ONE search query from the current section."""
    protein_ctx = state["protein_context"]
    research_idx = state.get("research_idx", 0)
    search_idx = state.get("search_idx", 0)
    sections = state.get("research_sections", [])
    history = list(state.get("history", []))
    ui_lang = _resolve_ui_lang(state)
    executions = list(state.get("tool_executions", []))
    current_search_results = list(state.get("current_search_results", []))
    identities = state.get("current_search_identities") if search_idx else []
    coverage = list(state.get("current_search_coverage", [])) if search_idx else []

    # Remove the progress message even when the budget expired after announcing it.
    if history and history[-1].get("phase") == "research_search":
        history.pop()

    if research_idx >= len(sections) or len(protein_ctx.tool_history) >= AGENT_CHAT_MAX_TOOL_CALLS:
        return {"status": "research_steps_done", "history": history}

    section = sections[research_idx]
    queries = section.get("search_queries", [])

    if search_idx == 0:
        section_title = (
            f"**第 {research_idx + 1}/{len(sections)} 节：** {section['section_name']}"
            if ui_lang == "zh"
            else f"**Section {research_idx + 1}/{len(sections)}:** {section['section_name']}"
        )
        history.append({
            "role": "assistant",
            "content": section_title,
            "role_id": "principal_investigator",
            "phase": "research_section",
            "kind": "status",
        })

    if search_idx < len(queries):
        sq = queries[search_idx]
        # Lighter fan-out for Expert UX: fewer sources, less timeline noise.
        chains = config.get("configurable", {}).get("chains", {})
        new_keys = []
        research_search_runner = chains.get("research_search_runner")
        if research_search_runner is not None:
            # Research harnesses may supply a restricted evidence provider.
            # Never fall back to global search tools after an injected failure.
            search_results_list, search_logged = await research_search_runner(sq)
        else:
            search_results_list, search_logged = await asyncio.to_thread(
                _run_section_search, sq, None, "lite", identities=new_keys
            )
        current_search_results, identities = merge_section(
            current_search_results, identities, search_results_list, new_keys
        )

        # Record in protein_ctx only — do NOT push into chat tool_executions
        # (those cards drown sub-reports and inflate PipelineProgress counts).
        step_off = len(protein_ctx.tool_history) + 1
        summary_inputs = {"query": sq, "sources": [t[0] for t in (search_logged or [])]}
        outcomes = [(name, search_outcome(raw)) for name, _, raw in (search_logged or [])]
        coverage.append(_coverage(len(search_results_list), outcomes))
        tool_states = [{"tool": name, "ok": r.ok} for name, r in outcomes]
        # The historical success flag records any delivery. It does not promise full coverage.
        summary_outputs = {
            "success": bool(search_results_list) or any(row["ok"] for row in tool_states),
            "merged_hits": len(search_results_list or []),
            "tools": tool_states,
        }
        protein_ctx.add_tool_call(
            step_off, "research_search", summary_inputs, summary_outputs, cached=False
        )
        # Keep raw calls in protein_ctx for debugging / report citations, but
        # do NOT push each query_arxiv/… into chat history or tool_executions.
        for tname, tinputs, toutputs in search_logged or []:
            protein_ctx.add_tool_call(
                len(protein_ctx.tool_history) + 1,
                tname,
                tinputs,
                toutputs,
                cached=False,
            )

        history.append({
            "role": "assistant",
            "content": _summarize_query_results(
                sq, search_results_list, search_logged, ui_lang
            ),
            "role_id": "principal_investigator",
            "phase": "research_search_done",
            "kind": "status",
        })

    return {
        "history": history,
        "tool_executions": executions,
        "current_search_results": current_search_results,
        "current_search_identities": identities or [],
        "current_search_coverage": coverage,
        "search_idx": search_idx + 1,
        "status": "research_search_done",
    }
