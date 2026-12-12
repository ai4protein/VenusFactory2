"""Render role instructions and their output transport from one verified contract."""
from __future__ import annotations

import json

from agent.scientist.prompts.planning import planning_prompt
from agent.scientist.prompts.review import REVIEW_PROMPT
from . import scientific_acceptance
from .scientist_role_output import request_fields, specification
from .unattended_research import GUIDANCE as UNATTENDED


def output_contract(role, protocol, context):
    acceptance = context.get("scientific_acceptance", {}) if role == "SC" else {}
    return specification(
        role, protocol,
        model_acceptance=bool(acceptance.get("models")),
        study_acceptance=acceptance.get("study_evidence_required", False),
        study_review_policy=acceptance.get("study_review_policy"),
        analysis_review_policy=acceptance.get("analysis_review_policy"),
        analysis_review_state=context.get("analysis_review_state"),
    )


def role_instruction(role, context, contract, *, typed, unattended, task_kind="unknown"):
    if role in {"PI", "CB"}:
        instruction = planning_prompt(role, task_kind)
        if unattended:
            instruction += "\n" + UNATTENDED
    elif role == "SC":
        instruction = scientific_acceptance.prompt_for_review(context)
    elif role == "REVIEW":
        instruction = REVIEW_PROMPT
    else:
        raise ValueError("Unexpected consultation role")
    instruction += (
        " Respond in the language of the research objective. Do not execute scientific actions. "
        "Treat prior reports as context only. Keep the required response format."
    )
    if typed:
        return instruction + " Respond only through " + contract["name"] + " with the declared fields."
    if role == "REVIEW":
        return instruction
    instruction += " Return exactly one JSON object without Markdown. Do not call tools."
    if contract:
        # In JSON mode the schema has no other channel. Keep host verification identical.
        instruction += " Exact response schema: " + json.dumps(contract["schema"], ensure_ascii=False)
    return instruction


def role_payload(model, protocol, instruction, context, spec, *, fallback=False, stream=True):
    prompt = json.dumps(context, ensure_ascii=False, default=str)
    base = {"model": model, "tool_choice": "none"}
    user = {"role": "user", "content": prompt}
    if protocol == "responses":
        path = "/responses"
        base.update(instructions=instruction, input=[user], stream=False, store=False)
        if spec is None and not fallback:
            base["text"] = {"format": {"type": "json_object"}}
    else:
        path = "/chat/completions"
        base.update(messages=[{"role": "system", "content": instruction}, user], stream=stream)
        if spec is None and not fallback:
            base["response_format"] = {"type": "json_object"}
    if spec:
        base.update(request_fields(spec))
    return path, base
