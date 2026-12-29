"""PI per-section sub-report nodes."""
from __future__ import annotations

from langchain_core.runnables import RunnableConfig

from agent.chat_agent_utils import _parse_sub_report_short_title
from agent.graph.common.lang import _resolve_ui_lang
from agent.graph.common.streaming import _stream_chain
from agent.graph.common.ui_text import _ui_text
from agent.graph.state import AgentState


async def research_sub_report_start_node(state: AgentState, config: RunnableConfig):
    """PI phase 2b (start): Append 'PI is writing sub-report' so UI updates before LLM runs."""
    research_idx = state.get("research_idx", 0)
    sections = state.get("research_sections", [])
    history = list(state.get("history", []))
    ui_lang = _resolve_ui_lang(state)
    if research_idx >= len(sections):
        return {"status": "research_steps_done"}
    section = sections[research_idx]
    history.append({
        "role": "assistant",
        "content": f"✍️ **Principal Investigator** 正在撰写小报告：**{section['section_name']}** …"
        if ui_lang == "zh" else
        f"✍️ **Principal Investigator** is writing the sub-report for: **{section['section_name']}** …",
        "role_id": "principal_investigator",
        "phase": "sub_report_writing",
    })
    return {"history": history}


def _section_references(rows, coverage, language, *, skipped_queries=0):
    """Preserve uncertainty in both the writing prompt and the saved section."""
    zh = language == "zh"
    lines = []
    if skipped_queries:
        unit = "search" if skipped_queries == 1 else "searches"
        lines.append(
            f"已达到工具调用上限，本节有 {skipped_queries} 项检索未执行。" if zh else
            f"The tool-call limit was reached with {skipped_queries} pending {unit} in this section."
        )
    if coverage and all(item == "unavailable" for item in coverage):
        lines.append("本节检索来源不可用。" if zh else "Search sources were unavailable for this section.")
    elif any(item in ("partial", "unavailable") for item in coverage):
        lines.append("本节检索不完整，部分来源不可用。" if zh else
                     "Search coverage was incomplete. Some sources were unavailable.")
    if "context" in coverage:
        lines.append("本节包含提供的上下文。" if zh else "This section includes supplied context.")
    if not lines and not rows:
        if coverage and all(item == "empty" for item in coverage):
            return "该小节没有检索结果。" if zh else "No search results for this section."
        return "本节缺少检索记录。" if zh else "No search record is available for this section."
    lines.extend(f"[{i}] {item}" for i, item in enumerate(rows, 1))
    return "\n\n".join(lines)


async def research_sub_report_node(state: AgentState, config: RunnableConfig):
    """PI phase 2b: Generate sub-report for the current section after searches are done."""
    chains = config.get("configurable", {}).get("chains", {})
    research_idx = state.get("research_idx", 0)
    sections = state.get("research_sections", [])
    history = list(state.get("history", []))
    ui_lang = _resolve_ui_lang(state)
    current_search_results = state.get("current_search_results", [])
    sub_reports = list(state.get("research_sub_reports", []))

    if research_idx >= len(sections):
        return {"status": "research_steps_done"}

    section = sections[research_idx]
    skipped = 0
    if state.get("status") == "research_steps_done":
        skipped = max(0, len(section.get("search_queries", [])) - state.get("search_idx", 0))
    search_results_str = _section_references(
        current_search_results, state.get("current_search_coverage", []), ui_lang, skipped_queries=skipped
    )

    rewrite_comment = state.get("sub_report_rewrite_comment", "")
    rewrite_mode = False
    if rewrite_comment:
        rewrite_mode = True
        prev_sub_report = ""
        for item in reversed(history):
            c = item.get("content", "")
            if item.get("role_id") == "principal_investigator" and c.startswith("# "):
                prev_sub_report = c
                break
        if ui_lang == "zh":
            search_results_str = (
                f"[用户已审阅之前的小报告并提出修改意见]\n\n"
                f"之前的小报告：\n{prev_sub_report}\n\n"
                f"用户修改意见：\n{rewrite_comment}\n\n"
                f"请根据用户的修改意见重写小报告。"
            )
        else:
            search_results_str = (
                f"[User reviewed the previous sub-report and provided revision feedback]\n\n"
                f"Previous sub-report:\n{prev_sub_report}\n\n"
                f"User feedback:\n{rewrite_comment}\n\n"
                f"Please revise the sub-report based on the user's feedback."
            )

    if history and (
        history[-1].get("phase") == "sub_report_writing"
        or "撰写小报告" in history[-1].get("content", "")
        or "writing sub-report" in history[-1].get("content", "").lower()
    ):
        history.pop()

    try:
        sub_report = await _stream_chain(
            chains["pi_sub_report"],
            {
                "section_name": section["section_name"],
                "focus": section["focus"],
                "search_results": search_results_str,
            },
            role_id="principal_investigator",
        )
        title, body = _parse_sub_report_short_title((sub_report or "").strip(), fallback_title=section["section_name"])
        history.append({"role": "assistant", "content": f"# {title}\n\n{body}", "role_id": "principal_investigator"})
        if rewrite_mode:
            sub_reports.append(f"### {title}\n\n**Sub-report (revised):**\n{body}")
        else:
            sub_reports.append(
                f"### {title}\n\n**References:**\n{search_results_str}\n\n**Sub-report:**\n{body}"
            )
    except Exception as e:
        failure = _ui_text(ui_lang, "sub_report_failed", section=section["section_name"], error=str(e))
        if skipped and not rewrite_mode:
            failure += f"\n\n**References:**\n{search_results_str}"
        sub_reports.append(failure)

    next_research_idx = research_idx + 1
    has_more_sections = next_research_idx < len(sections)
    # Default: auto-continue. Only pause when the session EXPLICITLY sets
    # review_sub_reports=True (must be injected into graph state; missing/
    # None/False all mean auto-continue so Expert does not stall on
    # Continue Research / Comment & Rewrite after every section).
    review_flag = state.get("review_sub_reports")
    review_sub_reports = review_flag is True or (
        isinstance(review_flag, str) and review_flag.strip().lower() in ("1", "true", "yes")
    )

    if has_more_sections and review_sub_reports:
        remaining = len(sections) - next_research_idx
        history.append({
            "role": "assistant",
            "content": _ui_text(
                ui_lang,
                "sub_report_checkpoint",
                section=section["section_name"],
                remaining=remaining,
            ),
            "role_id": "principal_investigator",
            # Keep this bubble out of the frontend "search process" fold.
            "kind": "checkpoint",
            "phase": "sub_report_checkpoint",
        })
        return {
            "history": history,
            "research_sub_reports": sub_reports,
            "research_idx": next_research_idx,
            "search_idx": 0,
            "current_search_results": [],
            "current_search_identities": [],
            "current_search_coverage": [],
            "sub_report_rewrite_comment": "",
            "status": "waiting_for_sub_report_review",
            "waiting_for": "sub_report_review",
            # Persist opt-in so the UI snapshot keeps showing the Continue card.
            "review_sub_reports": True,
        }

    return {
        "history": history,
        "research_sub_reports": sub_reports,
        "research_idx": next_research_idx,
        "search_idx": 0,
        "current_search_results": [],
        "current_search_identities": [],
        "current_search_coverage": [],
        "sub_report_rewrite_comment": "",
        "status": "research_step_done",
        "waiting_for": None,
    }
