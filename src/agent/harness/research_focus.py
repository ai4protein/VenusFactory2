"""Expose the few tools relevant to the current Scientist development stage."""
from __future__ import annotations

from agent.scientist.prompts.implementation import instructions as instructions
from mcp_tools.tools.tool_surface import WORKSPACE_PRIMITIVES

from .research_workspace import RESEARCH_TOOLS

_CHECKPOINT = "submit_research_checkpoint"
_REVIEW = "get_research_review_requirements"
_HANDOFF = (_REVIEW, "propose_research_capability", _CHECKPOINT)
_FOCUS_ALLOWED = WORKSPACE_PRIMITIVES.union(RESEARCH_TOOLS)


def _recommended(context):
    plan = context.get("plan", {})
    kind = plan.get("deliverable")
    if kind in {"analysis", "report", "tool"}:
        step = next((s for s in plan.get("steps", []) if s.get("status") != "completed"), None)
        verification = (step or {}).get("verification")
        if kind == "tool":
            if not step or verification in {"review", "delivery"}:
                return _HANDOFF
            return (_REVIEW, "write_session_file", "run_session_python")
        if verification == "execution":
            return ("read_session_file", "run_session_python", _CHECKPOINT)
        return ("read_session_file", "write_session_file", _CHECKPOINT)
    if kind != "model":
        return ()

    development = context.get("model_development", {})
    action = development.get("next_action", {})
    stage = action.get("stage", "evaluate_baseline")
    if stage == "repair_model":
        edit = action.get("tool")
        base = ("train_research_model", "get_research_baseline")
        return (edit, *base) if edit in {"write_session_file", "edit_session_file"} else base
    if stage == "evaluate_baseline":
        base = ("get_research_baseline", "train_research_model")
        return base if development.get("prepared_dataset") else ("prepare_research_dataset", *base)
    if stage in {"evaluate_revision", "revise_scientific_model"}:
        return ("train_research_model", "evaluate_research_model")
    if stage in {"submit_for_review", "revise_submission"}:
        return _HANDOFF
    return ()


def selected_tools(context, tools):
    """Expand only enabled contracts. Discovery and execution permissions remain separate."""
    available = {tool.name for tool in tools}
    return [name for name in _recommended(context) if name in available]


def repair_action(action, repair):
    """Prioritize a caller-verified current source failure without changing science stages."""
    if (action.get("stage") not in {"evaluate_baseline", "evaluate_revision"}
            or not isinstance(repair, dict) or not all(key in repair for key in ("path", "sha256", "code", "redacted", "source_check"))):
        return action
    tool = "edit_session_file" if repair["redacted"] else "write_session_file"
    # A new tool target must not inherit the previous tool's suggested arguments.
    base_action = {key: value for key, value in action.items() if key != "arguments"}
    return {**base_action, "stage": "repair_model", "resume_stage": action["stage"], "tool": tool,
            "source_file": repair["path"], "expected_sha256": repair["sha256"],
            "instruction": "Repair the current saved source identified by model_development.repair_source before another fit. "
                "Use its actual diagnostic and source hash. For local changes use edit_session_file; for structural changes "
                "a complete unredacted module may use write_session_file with expected_sha256. "
                "Preserve the planned method, data boundaries, evaluation reference and measured parent. "
                "Writing source is not a fitted or validated model: call train_research_model after repair, then checkpoint actual evidence."}


def admitted_tools(request, mapping):
    names = request.get("research_focus", [])
    if (not isinstance(names, list) or len(names) > 3
            or any(not isinstance(name, str) or name not in _FOCUS_ALLOWED for name in names)):
        raise ValueError("Invalid research tool focus")
    if _CHECKPOINT not in mapping:
        return set()
    return set(names).intersection(mapping)
