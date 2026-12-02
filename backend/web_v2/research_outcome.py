"""Scientist assessment and model-service evidence for the current iteration."""
import json

from utils.scoped_files import open_file


def latest_sc_review(state, folder):
    """Read the independent role's verdict for the latest recorded iteration."""
    cycles = state.get("cycles") or []
    index = cycles[-1].get("index") if cycles else None
    if folder is None or type(index) is not int or index < 0:
        return None
    try:
        with open_file(folder, f"episodes/cycle_{index:03d}/review.json", max_bytes=1024 * 1024) as stream:
            raw = json.load(stream)
        if not isinstance(raw, dict):
            return None
        # Model and study reviews also carry scientific evidence. Expose just
        # the shared, validated verdict fields in the UI and portable status.
        from agent.harness.native_expert_team import critic_decision
        review = critic_decision(json.dumps({key: raw[key] for key in ("decision", "summary", "issues")}, ensure_ascii=False))
    except (OSError, ValueError, KeyError, RecursionError):
        return None
    return {"cycle": index + 1, **review}


def _rate_limited_role(folder, index):
    """Attribute only the final rejected physical request in the trusted episode ledger."""
    try:
        with open_file(folder, f"episodes/cycle_{index:03d}/model_requests.jsonl") as stream:
            size = stream.seek(0, 2)
            stream.seek(max(0, size - 65536))
            tail = stream.read(65536).splitlines()
        if size > 65536:
            tail = tail[1:]  # The first receipt may be partial.
        chain = []
        last_call = 0
        for line in tail:
            row = json.loads(line)
            if not isinstance(row, dict):
                return None
            event, call = row.get("event"), row.get("call")
            if event == "request":
                if type(call) is not int or call <= last_call:
                    return None
                last_call, chain = call, [row]
            elif event in ("upstream_rejection", "response"):
                if type(call) is not int or call != last_call or len(chain) >= 3:
                    chain = []
                elif chain:
                    chain.append(row)
    except (OSError, ValueError, RecursionError):
        return None
    if len(chain) == 3:
        request, rejection, response = chain
        role = request.get("role_output")
        if (role in ("PI", "CB", "SC") and rejection["event"] == "upstream_rejection"
                and response["event"] == "response" and response.get("completed") is False
                and rejection.get("status") == response.get("status") == 429):
            return role
    return None


def _model_stop_reason(state, folder, sc_review):
    """Project the final cycle's host-recorded failure separately from its budget status."""
    cycles = state.get("cycles") or []
    if state["status"] not in {"budget_exhausted", "interrupted"} or not cycles:
        return None
    last = cycles[-1]
    index = last.get("index")
    events = state.get("events") or []
    if not events or type(index) is not int or index < 0:
        return None
    event = events[-1]
    if event.get("event") != "model_service_unavailable" or event.get("index") != index:
        return None
    http = event.get("http_status")
    from agent.harness.model_availability import model_service_failure
    issue = model_service_failure(http, ("quota",) if event.get("code") == "quota" else ())
    if not issue or issue["code"] != event.get("code"):
        return None
    goal = state["definition"]["goal"]
    usage = {"max_cycles": len(cycles), **state.get("usage", {})}
    limits = [key for key in ("max_cycles", "model_calls", "tool_calls", "wall_seconds")
              if key in goal and key in usage and usage[key] >= goal[key]]
    # A past cycle's verdict may still be present in progress when a later cycle stops.
    review = sc_review is not None if folder is not None else None
    reason = {"source": "model_gateway", "code": issue["code"], "http_status": http, "cycle": index + 1,
              "limits_reached": limits, "sc_review_recorded": review}
    if http == 429 and folder is not None:
        role = _rate_limited_role(folder, index)
        if role:
            reason["role"] = role
    return reason


def research_outcome(state, folder=None):
    """Read the current iteration once for all views of this response."""
    review = latest_sc_review(state, folder)
    return {"sc_review": review, "stop_reason": _model_stop_reason(state, folder, review)}


def model_stop_reason(state, folder=None):
    return research_outcome(state, folder)["stop_reason"]


_LIMIT_NAMES = {"max_cycles": "iterations", "model_calls": "model requests",
                "tool_calls": "tool calls", "wall_seconds": "elapsed time"}


def model_stop_text(reason):
    cause = {"quota": "Model provider quota exhausted", "authentication": "Model provider authentication failed",
             "access": "Model provider denied access", "rate_limit": "Model provider rate limit",
             "configuration": "Model provider route unavailable"}[reason["code"]]
    parts = [f'{cause} (HTTP {reason["http_status"]}) in iteration {reason["cycle"]}.']
    if role := reason.get("role"):
        parts.append(f"The {role} request was rate-limited.")
    if reason["sc_review_recorded"] is False:
        parts.append("SC review was not completed for this iteration.")
    if reason["limits_reached"]:
        parts.append("Run limits reached: " + ", ".join(_LIMIT_NAMES[key] for key in reason["limits_reached"]) + ".")
    return " ".join(parts)
