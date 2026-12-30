import asyncio
"""chat_api session / mode / gate / snapshot helpers.

Owns:
  - session access, request fingerprinting, online quota
  - chat_mode / engine resolution for streaming entrypoints
  - agent vs expert waiting-status gates (hard isolation)
  - session snapshot shaping for the frontend

Does **not** own skill discovery, read envelopes, or Expert plan guards —
those live in ``agent.skills`` / ``tools.skill`` / graph plan_helpers.

Pydantic models live in ``_models``. Heavy upload/archive helpers live in
``_uploads``. Both are re-exported from the package ``__init__`` for
external compatibility.
"""
import hashlib
import hmac
import json
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import HTTPException, Request
from fastapi.responses import StreamingResponse
from backend.web_v2.chat_api.background_stream import BackgroundStreamResponse

from agent.model_registry import get_model
from mcp_tools.common.common_utils import redact_path_text
from backend.web_v2.agent_execution import public_execution
from backend.web_v2.analytics_store import analytics_store
from backend.web_v2.chat_api._hooks_runtime import (
    _ONLINE_DAILY_CHAT_LIMIT,
    _SESSION_TOKEN_SECRET,
    _SESSION_TOKEN_TTL_HOURS,
    _cfg,
    _session_store,
)
from backend.web_v2.redact import redact_for_frontend

# ── SSE helpers ────────────────────────────────────────────────────────────

_SSE_HEADERS: dict[str, str] = {
    "Cache-Control": "no-cache, no-transform",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}


def _sse_response(body) -> "StreamingResponse":
    """Build a StreamingResponse that proxies/browsers will not buffer."""

    return BackgroundStreamResponse(
        body,
        media_type="text/event-stream",
        headers=dict(_SSE_HEADERS),
    )


# ── Runtime mode + request fingerprinting ──────────────────────────────────

def _runtime_mode() -> str:
    return _cfg.server.mode


def _extract_user_agent(request: Request) -> str:
    return (request.headers.get("user-agent", "") or "").strip().lower()


def _extract_origin(request: Request) -> str:
    return (request.headers.get("origin", "") or "").strip().lower()


def _extract_client_ip(request: Request) -> str:
    from backend.web_v2.online_access import client_ip
    return client_ip(request)


def _build_owner_fingerprint(request: Request) -> str:
    # NOTE: do NOT include Origin in the fingerprint. Browsers omit the
    # Origin header on default GET fetch() requests but include it on POST,
    # so mixing it in causes CREATE (POST, origin set) and LIST (GET, origin
    # empty) for the same user to produce different fingerprints — and the
    # user's own session never shows in their sidebar.
    ip = _extract_client_ip(request)
    ua = _extract_user_agent(request)
    raw = f"{ip}|{ua}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _session_owner_key_for_request(request: Request) -> str:
    if _runtime_mode() != "online":
        return "local"
    return _visitor_owner_key(request) or _build_owner_fingerprint(request)


def _visitor_owner_key(request):
    from backend.web_v2.online_access import COOKIE, fingerprint
    value = getattr(getattr(request, "state", None), "quota_visitor", "") or getattr(request, "cookies", {}).get(COOKIE, "")
    return "visitor:" + fingerprint(value) if len(value) == 64 and all(ch in "0123456789abcdef" for ch in value) else ""


def _historical_session_ids(request):
    from backend.web_v2.online_access import AccessStore
    owner = _visitor_owner_key(request)
    return AccessStore().owned_chat_ids(owner.removeprefix("visitor:")) if owner else set()


# ── Session access tokens (HMAC) ───────────────────────────────────────────

def _hash_session_token(raw_token: str) -> str:
    return hmac.new(_SESSION_TOKEN_SECRET.encode("utf-8"), raw_token.encode("utf-8"), hashlib.sha256).hexdigest()


def _issue_session_access_token(state: dict[str, Any], request: Request) -> tuple[str, str]:
    raw_token = secrets.token_urlsafe(48)
    expires_at = datetime.now(UTC) + timedelta(hours=_SESSION_TOKEN_TTL_HOURS)
    state["session_token_hash"] = _hash_session_token(raw_token)
    state["token_expires_at"] = expires_at.isoformat()
    state["owner_key"] = _session_owner_key_for_request(request)
    return raw_token, state["token_expires_at"]


def _extract_session_token(request: Request) -> str:
    custom = (request.headers.get("x-session-access-token", "") or "").strip()
    if custom:
        return custom
    auth = (request.headers.get("authorization", "") or "").strip()
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return ""


async def get_visible_session_ids(request: Request) -> set[str]:
    owner_key = _session_owner_key_for_request(request)
    if _runtime_mode() != "online":
        sids = await _session_store.list_ids(None)
        return set(sids)
    summaries = await _session_store.list_summaries(owner_key, extra_session_ids=await asyncio.to_thread(_historical_session_ids, request))
    sids = [row["session_id"] for row in summaries]
    from backend.web_v2.online_visibility import OnlineVisibility
    return set(sids) - OnlineVisibility().hidden_ids("chat")


# ── Text utilities ─────────────────────────────────────────────────────────

def _is_zh_text(text: str) -> bool:
    raw = str(text or "")
    return any("一" <= ch <= "鿿" for ch in raw)


def _should_skip_research(questions: list[dict[str, Any]], answers: list[dict[str, Any]]) -> bool:
    for i, ans in enumerate(answers):
        if i >= len(questions):
            break
        opts = questions[i].get("options", []) or []
        selected = ans.get("selected_options", []) or []
        custom = str(ans.get("custom_text", "") or "").strip().lower()
        for idx in selected:
            if isinstance(idx, int) and 0 <= idx < len(opts):
                text = str(opts[idx]).strip().lower()
                if ("skip research" in text) or ("跳过 research" in text):
                    return True
        if custom and ("skip research" in custom or "跳过research" in custom or "跳过 research" in custom):
            return True
    return False


# ── Snapshot / redaction ───────────────────────────────────────────────────

def _to_json(data: dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


# Dict keys whose values must always be redacted (mirrors web_v2.redact
# logic) — duplicated here to keep _redact_obj self-contained and avoid an
# import cycle with the recursive walker.
_SECRET_KEY_NAMES_LOWER = frozenset({
    "api_key", "apikey", "api-key",
    "secret", "secret_key", "secret-key",
    "access_token", "access-token", "refresh_token", "refresh-token",
    "bearer", "password", "passwd",
    "private_key", "private-key", "client_secret", "client-secret",
    "openai_api_key", "anthropic_api_key", "deepseek_api_key", "dmxapi_api_key",
    "moonshot_api_key", "google_api_key", "hf_token", "huggingface_token",
    "aws_access_key_id", "aws_secret_access_key", "aws_session_token",
    "github_token", "gh_token",
})


def _redact_obj(value: Any) -> Any:
    """Snapshot redaction: project-root → ".", host topology → marker,
    API-key values → [REDACTED]. Walks dict/list recursively; dict values
    keyed by a secret-shaped name are unconditionally redacted (covers
    JSON tool outputs where key and value are separate strings)."""
    if isinstance(value, dict):
        out: dict[Any, Any] = {}
        for k, v in value.items():
            if (isinstance(k, str) and isinstance(v, str)
                    and k.lower().replace("-", "_") in _SECRET_KEY_NAMES_LOWER):
                out[k] = "[REDACTED]" if v else v
            else:
                out[k] = _redact_obj(v)
        return out
    if isinstance(value, list):
        return [_redact_obj(v) for v in value]
    if isinstance(value, str):
        # Project-root → "." first (most readable for known paths), then
        # generic /home/X / key-value redaction picks up the rest.
        return redact_for_frontend(redact_path_text(value))
    return value


def _resolve_engine(
    payload_engine: str | None,
    model_id: str | None,
    chat_mode: str | None = None,
) -> str:
    """Decide whether this turn runs through kimi-code or LangGraph.

    Precedence:
      1. Explicit ``chat_mode`` (science_agent→kimi-code, science_expert→graph)
      2. Model registry ``engine: kimi-code``
      3. Explicit ``engine`` on the request payload
      4. Default: ``graph``
    """
    from agent.research_modes import MODES, get_research_mode

    if chat_mode in MODES:
        return get_research_mode(chat_mode).engine
    if model_id:
        spec = get_model(model_id)
        if spec is not None and (spec.engine or "graph") == "kimi-code":
            return "kimi-code"
    if payload_engine in ("kimi-code", "graph"):
        return payload_engine
    return "graph"


def _resolve_chat_mode(engine: str, chat_mode: str | None = None) -> str:
    """Normalize chat_mode for session state / snapshots."""
    if chat_mode in ("science_agent", "science_expert"):
        return chat_mode
    return "science_agent" if engine == "kimi-code" else "science_expert"


def _infer_chat_mode(state: dict[str, Any]) -> str:
    """Return session chat_mode, inferring from engine when missing."""
    mode = state.get("chat_mode")
    if mode in ("science_agent", "science_expert"):
        return mode
    engine = state.get("engine") or ""
    if not engine:
        llm = state.get("llm")
        model_id = getattr(llm, "model_name", "") if llm is not None else ""
        if model_id == "kimi-code":
            engine = "kimi-code"
    return _resolve_chat_mode(engine, None)


def _is_agent_session(state: dict[str, Any]) -> bool:
    """Science Agent = kimi-code only (hard-split from Expert graph)."""
    return _infer_chat_mode(state) == "science_agent" or state.get("engine") == "kimi-code"


def _is_expert_session(state: dict[str, Any]) -> bool:
    """Science Expert = LangGraph PI→CB→MLS→SC only."""
    return not _is_agent_session(state)


_AGENT_WAITING_STATUSES = frozenset({
    "waiting_for_kimi_question",
    "waiting_for_kimi_approval",
})
_EXPERT_WAITING_STATUSES = frozenset({
    "waiting_for_clarification",
    "waiting_for_plan_confirmation",
    "waiting_for_iteration",
    "waiting_for_step_review",
    "waiting_for_sub_report_review",
})


def clear_agent_gates(state: dict[str, Any]) -> None:
    """Drop kimi AskUser / Approve leftovers so Expert cannot be hijacked."""
    state.pop("kimi_pending_question", None)
    state.pop("kimi_pending_approval", None)
    state.pop("approval_prompt", None)
    state.pop("plan_markdown", None)
    if state.get("waiting_for") in ("kimi_question", "kimi_approval"):
        state["waiting_for"] = ""
    if state.get("status") in _AGENT_WAITING_STATUSES:
        state["status"] = ""


def clear_expert_gates(state: dict[str, Any]) -> None:
    """Drop Expert checkpoint leftovers so Agent turns stay on kimi-code."""
    if state.get("waiting_for") in (
        "clarification",
        "plan_confirmation",
        "sub_report_review",
        "step_review",
        "iteration",
        "skip_to_plan",
        "clarification_answered",
        "resume_plan",
        "resume_research",
    ):
        state["waiting_for"] = ""
    if state.get("status") in _EXPERT_WAITING_STATUSES:
        state["status"] = ""
    # Fresh Agent turn should not inherit Expert clarification form payload.
    if state.get("waiting_for") not in ("kimi_question", "kimi_approval"):
        state["clarification_questions"] = []
        state["clarification_answers"] = []
        state["plan"] = []


def _snapshot_kimi_pending_question(state: dict[str, Any]) -> dict[str, Any] | None:
    """Public, redacted view of a pending AskUserQuestion (no reverse-map ids)."""
    if not _is_agent_session(state):
        return None
    pending = state.get("kimi_pending_question")
    if not isinstance(pending, dict) or not pending:
        return None
    questions = state.get("clarification_questions") or []
    return {
        "question_id": str(pending.get("question_id") or ""),
        "question_count": len(questions) if isinstance(questions, list) else 0,
    }


def _snapshot_kimi_pending_approval(state: dict[str, Any]) -> dict[str, Any] | None:
    """Public view of a pending tool/plan approval for ApprovalCard."""
    if not _is_agent_session(state):
        return None
    pending = state.get("kimi_pending_approval")
    if not isinstance(pending, dict) or not pending:
        return None
    plan = str(
        pending.get("plan_markdown")
        or state.get("plan_markdown")
        or ""
    )
    prompt = str(
        pending.get("approval_prompt")
        or state.get("approval_prompt")
        or ""
    )
    return {
        "approval_id": str(pending.get("approval_id") or ""),
        "tool_name": str(pending.get("tool_name") or ""),
        "option_labels": list(pending.get("option_labels") or []),
        "approval_prompt": redact_for_frontend(prompt) if prompt else "",
        "plan_markdown": redact_for_frontend(plan) if plan else "",
    }


def _agent_failure_code(state: dict[str, Any]) -> str:
    """Expose a stable category after refresh, never a raw runtime/provider error."""
    if state.get("status") not in ("failed", "error"):
        return ""
    code = state.get("agent_failure_code")
    if code in (
        "model_response_empty", "model_response_refused", "upstream_timeout",
        "upstream_rate_limited", "model_call_budget_exhausted", "context_limit",
        "model_response_invalid", "model_unavailable", "model_access_401", "model_access_403",
    ):
        return code
    if state.get("error") == "The model returned no answer. Please retry or choose another model.":
        return "model_response_empty"
    return "agent_failed"


def _snapshot(state: dict[str, Any]) -> dict[str, Any]:
    waiting_for = state.get("waiting_for", "")
    waiting_for_str = waiting_for if isinstance(waiting_for, str) else ""
    chat_mode = _infer_chat_mode(state)
    is_agent = chat_mode == "science_agent"
    engine = state.get("engine") or ("kimi-code" if is_agent else "graph")
    plan_md = str(state.get("plan_markdown") or "") if is_agent else ""
    approval_prompt = str(state.get("approval_prompt") or "") if is_agent else ""
    # Expert PI clarification vs Agent AskUser both use clarification_questions,
    # but never cross-expose Agent approval markdown into Expert snapshots.
    return {
        "session_id": state.get("session_id"),
        "event_cursor": (str(state["_agent_run_id"]) + ":" + str(state.get("_agent_event_seq", 0))) if state.get("_agent_run_id") else "",
        "model_name": (state["agent_execution"]["profile"]["model"]["model"] if is_agent and state.get("agent_execution") else getattr(state.get("llm"), "model_name", "")),
        "execution": public_execution(state) if is_agent else None,
        "agent_last_outcome": state.get("agent_last_outcome", "") if is_agent else "",
        "agent_failure_code": _agent_failure_code(state) if is_agent else "",
        "agent_context": dict(state.get("agent_context") or {}) if is_agent else None,
        "agent_turn_count": state.get("agent_turn_count", 0) if is_agent else None,
        "created_at": str(state.get("created_at", "")),
        "history": _redact_obj(list(state.get("history", []))),
        "conversation_log": _redact_obj(list(state.get("conversation_log", []))),
        "tool_executions": _redact_obj(list(state.get("tool_executions", []))),
        "status": state.get("status", ""),
        "clarification_questions": list(state.get("clarification_questions", [])),
        "plan": list(state.get("plan", [])) if not is_agent else [],
        "waiting_for": waiting_for_str,
        "engine": engine,
        "chat_mode": chat_mode,
        # Explicit opt-in only — missing/False means Expert auto-continues
        # sub-reports (frontend hides the Continue/Rewrite checkpoint).
        "review_sub_reports": (state.get("review_sub_reports") is True) and not is_agent,
        "full_manuscript": (state.get("full_manuscript") is True) and not is_agent,
        # kimi security policy: tool calls our policy refused (most recent last)
        "security_events": _redact_obj(list(state.get("security_events", []))) if is_agent else [],
        # Science Agent interactive gates (AskUser / Approve) — never on Expert
        "pending_interaction": _redact_obj(state.get("pending_interaction")) if is_agent else None,
        "kimi_pending_question": _snapshot_kimi_pending_question(state),
        "kimi_pending_approval": _snapshot_kimi_pending_approval(state),
        "approval_prompt": redact_for_frontend(approval_prompt) if approval_prompt else "",
        "plan_markdown": redact_for_frontend(plan_md) if plan_md else "",
        # Agent context bar (tokens / usage / plan_mode) — Expert omits.
        "kimi_context": (
            dict(state.get("kimi_context") or {})
            if is_agent and isinstance(state.get("kimi_context"), dict)
            else None
        ),
        "kimi_plan_mode": bool(state.get("kimi_plan_mode")) if is_agent else False,
    }


def _append_dialogue_memory(state: dict[str, Any], user_input: str, final_output: str) -> None:
    user = (user_input or "").strip()
    assistant = (final_output or "").strip()
    if not user or not assistant:
        return
    memory = state.setdefault("dialogue_memory", [])
    memory.append(
        {
            "user": user,
            "assistant": assistant,
            "timestamp": datetime.now().isoformat(),
        }
    )
    if len(memory) > 10:
        del memory[:-10]


# ── Session retrieval + access check ───────────────────────────────────────

async def _get_session_or_404(session_id: str) -> dict[str, Any]:
    if _runtime_mode() == "online":
        from backend.web_v2.online_visibility import OnlineVisibility
        if OnlineVisibility().is_hidden("chat", session_id):
            raise HTTPException(404, "Conversation not found")
    state = await _session_store.get(session_id)
    if state is None:
        raise HTTPException(status_code=404, detail=f"Session not found: {session_id}")
    return state


def _assert_session_access(state: dict[str, Any], request: Request) -> None:
    if _runtime_mode() != "online":
        return
    from backend.web_v2.online_visibility import OnlineVisibility
    if OnlineVisibility().is_hidden("chat", state["session_id"]):
        raise HTTPException(404, "Conversation not found")
    actual_owner = str(state.get("owner_key", ""))
    visitor_owner = _visitor_owner_key(request)
    if visitor_owner:
        if actual_owner == visitor_owner:
            return
        if not actual_owner.startswith("visitor:") and state["session_id"] in _historical_session_ids(request):
            return
    expected_owner = _build_owner_fingerprint(request)
    if actual_owner != expected_owner:
        raise HTTPException(
            status_code=403,
            detail={"code": "SESSION_OWNER_MISMATCH", "message": "You do not have access to this session."},
        )
    _assert_session_token(state, request)


def _assert_session_token(state: dict[str, Any], request: Request) -> None:
    """Verify a session capability, including for opt-in desktop integrations."""
    token = _extract_session_token(request)
    if not token:
        raise HTTPException(
            status_code=401,
            detail={"code": "SESSION_TOKEN_REQUIRED", "message": "Session access token is required."},
        )
    expected_hash = str(state.get("session_token_hash", ""))
    if not expected_hash or not hmac.compare_digest(expected_hash, _hash_session_token(token)):
        raise HTTPException(
            status_code=403,
            detail={"code": "SESSION_TOKEN_INVALID", "message": "Session access token is invalid."},
        )
    expires_raw = str(state.get("token_expires_at", "")).strip()
    if expires_raw:
        try:
            expires_at = datetime.fromisoformat(expires_raw.replace("Z", "+00:00"))
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=UTC)
        except ValueError:
            expires_at = datetime.now(UTC) - timedelta(seconds=1)
        if datetime.now(UTC) >= expires_at:
            raise HTTPException(
                status_code=401,
                detail={"code": "SESSION_TOKEN_EXPIRED", "message": "Session access token has expired."},
            )


# ── Online quota gating ────────────────────────────────────────────────────

async def _consume_online_chat_quota_or_429(request: Request, session_id: str, mode: str = "agent") -> None:
    from backend.web_v2.online_access import admit
    await asyncio.to_thread(admit, request, "chat:" + session_id, mode)


async def _get_online_chat_quota_status(request: Request) -> dict[str, Any]:
    from backend.web_v2.online_access import status
    return await asyncio.to_thread(status, request)


def _record_access_event(request: Request, endpoint: str) -> None:
    try:
        analytics_store.record_access_event(
            ts=datetime.now(UTC).isoformat(),
            endpoint=endpoint,
            owner_key=_session_owner_key_for_request(request),
            ip=_extract_client_ip(request),
            user_agent=_extract_user_agent(request),
        )
    except Exception:
        pass
