"""Public failure hints from gateway evidence, without provider bodies or paths."""

import json
from collections import deque
from pathlib import Path

from .context_limit_error import is_context_limit


def public_failure(path, fallback="runtime_error"):
    code = fallback
    try:
        with Path(path).open() as log:
            rows = [json.loads(line) for line in deque(log, maxlen=64)]
    except (OSError, ValueError):
        rows = []
    for index in range(len(rows) - 1, -1, -1):
        row = rows[index]
        if row.get("event") == "response":
            if row.get("completed"):
                shape = row.get("response_completion")
                if (
                    row.get("status") == 200 and isinstance(shape, dict)
                    and shape.get("malformed") is False and shape.get("provider_error") is False
                    and (shape.get("streaming") is False or shape.get("done") is True)
                ):
                    if (shape.get("refusal_present") is True
                            and shape.get("finish_reasons") in (["stop"], ["length"], ["content_filter"])):
                        code = "model_response_refused"
                    elif (shape.get("content_present") is False and shape.get("tools_present") is False
                          and shape.get("finish_reasons") in (["stop"], ["length"])):
                        code = "model_response_empty"
                break
            status = row.get("status")
            call = row.get("call")
            overflow = type(call) is int and any(
                prior.get("call") == call and is_context_limit(prior, status)
                for prior in rows[:index]
            )
            if status == 200 and row.get("error_type") == "EmptyChatResponse":
                code = "model_response_empty"
            elif overflow:
                code = "context_limit"
            elif status == 429:
                code = "upstream_rate_limited"
            elif status in {401, 403}:
                code = f"model_access_{status}"
            elif status is not None and status != 200:
                code = "model_unavailable"
            elif row.get("error_type") in {"TimeoutError", "ReadTimeout", "ConnectTimeout", "PoolTimeout"}:
                code = "upstream_timeout"
            else:
                code = "model_response_invalid"
            break
        if row.get("event") == "budget_rejected":
            code = "model_call_budget_exhausted"
            break
        if row.get("event") == "policy_rejected":
            code = "model_protocol_incompatible"
            break
    messages = {
        "context_limit": "The model request exceeded its context window.",
        "model_call_budget_exhausted": "This run reached its model request limit.",
        "upstream_rate_limited": "Model provider returned 429 (rate limited). Please try again later.",
        "upstream_timeout": "Model response timed out. Please retry.",
        "model_unavailable": "Model temporarily unavailable. Choose another model or retry later.",
        "model_access_401": "Model provider authentication failed (401).",
        "model_access_403": "Model provider access denied (403).",
        "model_response_invalid": "Model returned an incomplete response. Please retry.",
        "model_response_empty": "The model returned no answer. Please retry or choose another model.",
        "model_response_refused": "The model declined this request.",
        "model_protocol_incompatible": "Model request is incompatible with the selected harness.",
    }
    return {"code": code, "message": messages.get(code, "Agent turn did not complete: " + fallback)}


def research_failure(path, error):
    """Explain generic native failures without replacing specific research errors.

    This is diagnostic only; service-block and retry policy remain separate.
    """
    import httpx

    if isinstance(error, httpx.HTTPStatusError) and error.request.url.host == "127.0.0.1":
        # The relay returns 400 to stop SDK retries after an upstream 429.
        # Only the terminal gateway receipt can establish the provider cause.
        from .model_availability import model_service_blocker

        status = error.response.status_code
        blocker = model_service_blocker(path)
        if blocker and (status == blocker["http_status"] or (status == 400 and blocker["http_status"] == 429)):
            return {"error_type": type(error).__name__,
                    **{key: blocker[key] for key in ("code", "http_status", "message")}}
        return {"error_type": type(error).__name__, "http_status": status,
                "message": f"Research gateway returned HTTP {status}."}

    message = str(error)
    result = {"error_type": type(error).__name__, "message": message[:400]}
    if type(error) is RuntimeError and message in {
        "runtime_error", "protocol_failed", "incomplete", "timeout", "Native turn failed"
    }:
        hint = public_failure(path, fallback=message)
        if hint["code"] != message:
            result.update(code=hint["code"], message=hint["message"])
    return result
