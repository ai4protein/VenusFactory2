"""Session-scoped, opt-in access to the retrospective evidence notebook."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from functools import partial
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
from typing import Literal
import uuid

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from . import http_security, online_access
from .redact import redact_obj_for_frontend

router = APIRouter(prefix="/sessions/{session_id}/evidence")
_RUN_ID = r"^[0-9a-f]{32}$"
_DESKTOP_MODEL = "gpt-6.3-astra"
_PRIVATE = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}
_FIELDS = frozenset({
    "id", "topic", "step", "status", "summary", "route", "model", "total_tokens",
    "decision", "decision_reason", "error", "created_at", "parent_id", "generation", "governor",
    "feedback_year", "feedback_label",
})


class EvidenceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    step: Literal["agent", "scientist", "researcher"]
    topic: Literal["review_indexing", "open_access"]
    parent_id: str | None = Field(default=None, pattern=_RUN_ID)


@dataclass(frozen=True)
class Access:
    directory: Path
    route: str
    model: str
    steps: tuple[str, ...]
    catalog_id: str = ""


def _check_origin(request: Request, *, desktop: bool) -> None:
    # GET requests from same-origin fetch commonly have no Origin header.
    headers = request.headers
    forbidden = HTTPException(403, "Open this conversation directly on its original host.")
    if len(headers.getlist("host")) != 1 or len(headers.getlist("origin")) > 1:
        raise forbidden
    if headers.get("sec-fetch-site", "same-origin") not in {"none", "same-origin"}:
        raise forbidden
    if request.method == "POST" and not headers.get("origin"):
        raise forbidden
    try:
        if desktop:
            if any(name in {"forwarded", "via", "x-real-ip"} or name.startswith("x-forwarded-")
                   for name in headers):
                raise forbidden
            if not request.client or not ipaddress.ip_address(request.client.host).is_loopback:
                raise forbidden
            expected = http_security.normalized_origin(request.url.scheme + "://" + headers["host"])
            if expected[1] != "localhost" and not ipaddress.ip_address(expected[1]).is_loopback:
                raise forbidden
        else:
            expected = http_security._expected_origin(request)
        if "origin" in headers and http_security.normalized_origin(headers["origin"]) != expected:
            raise forbidden
    except ValueError:
        raise forbidden from None


async def _session(request: Request, session_id: str, *, online: bool) -> tuple[Path, str]:
    from .chat_api import _shared
    from .chat_api._hooks_runtime import _SESSION_DB_PATH

    if _shared._runtime_mode() != ("online" if online else "local"):
        raise HTTPException(403, "The runtime mode is inconsistent.")
    state = await _shared._get_session_or_404(session_id)
    _shared._assert_session_access(state, request)
    if not online:
        # Ordinary local chat trusts the local deployment. Desktop quota and
        # notebook downloads additionally require the originating chat token.
        _shared._assert_session_token(state, request)
    owner = state.get("owner_key")
    if not owner or state.get("session_id") != session_id:
        raise HTTPException(404, "Conversation not found.")
    return Path(_SESSION_DB_PATH).resolve().parent, owner


def _free_binding(identifier: str) -> str:
    from agent.harness.catalog import free_model
    from .research_report import model_option

    option, _ = model_option(identifier)
    if not free_model(option.binding) or option.binding.protocol != "chat_completions":
        raise ValueError("Expected a listed free chat model.")
    return option.binding.model


async def _access(session_id: str, request: Request) -> Access:
    online = online_access.online()
    if not online and os.environ.get("WEBUI_V2_MODE", "").strip().lower() == "online":
        raise HTTPException(403, "The runtime mode is inconsistent.")
    _check_origin(request, desktop=not online)
    root, owner = await _session(request, session_id, online=online)
    route = "free" if online else "desktop"
    key = hashlib.sha256(json.dumps([route, owner, session_id]).encode()).hexdigest()
    directory = root / "evidence-notebooks" / key
    if directory.resolve() != directory:
        raise HTTPException(403, "Invalid conversation storage.")
    if online:
        identifier = os.environ.get("VENUS_EVIDENCE_FREE_MODEL", "")
        if re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", identifier):
            try:
                model = await asyncio.to_thread(_free_binding, identifier)
            except (OSError, ValueError, LookupError):
                pass
            else:
                return Access(directory, route, model, ("agent", "researcher"), identifier)
    elif os.environ.get("VENUS_EVIDENCE_DESKTOP") == "1":
        return Access(directory, route, _DESKTOP_MODEL, ("agent", "scientist", "researcher"))
    return Access(directory, route, "", ())


def _free_complete(identifier, model, prompt, fields, row):
    """Synchronous notebook callback. No implicit route changes or paid fallback."""
    from agent.scientist.literature_fallback.accounting import usage
    from .research_report import complete

    if (not online_access.online() or os.environ.get("VENUS_EVIDENCE_FREE_MODEL") != identifier
            or _free_binding(identifier) != model):
        raise ValueError("The online model is unavailable.")
    messages = [
        {"role": "system", "content": "Return one JSON object only. All values must be strings. "
         "Use exactly these keys: " + json.dumps(fields)},
        {"role": "user", "content": prompt},
    ]
    answer, truncated = asyncio.run(complete(
        identifier, messages, output_tokens=4096, on_usage=lambda data: row.update(usage(data))
    ))
    if truncated:
        raise ValueError("Incomplete model answer.")
    return answer


def _public(run):
    data = {key: run[key] for key in _FIELDS if key in run}
    return redact_obj_for_frontend(data)


async def _call(function, *args, **kwargs):
    try:
        return await asyncio.to_thread(function, *args, **kwargs)
    except FileNotFoundError:
        raise HTTPException(404, "Evidence record not found.") from None
    except ValueError:
        raise HTTPException(400, "Check the topic and previous evidence record.") from None
    except RuntimeError:
        raise HTTPException(409, "An evidence step is still running.") from None
    except OSError:
        raise HTTPException(503, "Evidence storage unavailable.") from None


def _notebook():
    from agent.scientist.evidence_lab import notebook
    return notebook


@router.get("")
async def history(session_id: str, request: Request, response: Response):
    access = await _access(session_id, request)
    response.headers.update(_PRIVATE)
    runs = await _call(_notebook().list_runs, access.directory) if access.steps else []
    result = {"enabled": bool(access.steps), "route": access.route, "model": access.model,
              "steps": access.steps, "runs": [_public(run) for run in runs]}
    if access.route == "desktop" and "scientist" in access.steps:
        result["diagnostics"] = True
        if os.getenv("VENUS_EVIDENCE_GOVERNOR") == "learning-v1":
            result["new_governor"] = "learning-v1"
    return result


@router.get("/{run_id}/diagnostic")
async def diagnostic(session_id: str, run_id: str, request: Request, response: Response):
    access = await _access(session_id, request)
    if access.route != "desktop" or "scientist" not in access.steps or not re.fullmatch(_RUN_ID, run_id):
        raise HTTPException(404, "Evidence record not found.")
    response.headers.update(_PRIVATE)
    return await _call(_notebook().diagnostic, access.directory, run_id)


@router.post("")
async def execute(session_id: str, payload: EvidenceRequest, request: Request, response: Response):
    access = await _access(session_id, request)
    if payload.step not in access.steps:
        raise HTTPException(403, "This evidence step is disabled on this instance.")
    if ((payload.step == "agent" and payload.parent_id)
            or (payload.step == "researcher" and not payload.parent_id)):
        raise HTTPException(400, "Invalid parent for this step.")
    notebook = _notebook()
    complete = admit = None
    if access.route == "free":
        if payload.parent_id:
            records = await _call(notebook.list_runs, access.directory)
            if not any(row["id"] == payload.parent_id and row["step"] == "agent"
                       and row["status"] == "complete" and row["topic"] == payload.topic for row in records):
                raise HTTPException(400, "Choose a completed Agent record from this conversation.")
        # A notebook step makes a fresh model call, even on an existing chat.
        # Reusing the chat's admission would allow unlimited calls in one session.
        admit = partial(online_access.admit, request, "evidence:" + uuid.uuid4().hex, payload.step)
        complete = partial(_free_complete, access.catalog_id, access.model)
    response.headers.update(_PRIVATE)
    run = await _call(notebook.execute, access.directory, payload.step, payload.topic, payload.parent_id,
                      complete=complete, model=access.model, admit=admit)
    return _public(run)


@router.get("/{run_id}/bundle")
async def download(session_id: str, run_id: str, request: Request):
    access = await _access(session_id, request)
    if not access.steps or not re.fullmatch(_RUN_ID, run_id):
        raise HTTPException(404, "Evidence record not found.")
    content = await _call(_notebook().bundle, access.directory, run_id)
    return Response(content=content, media_type="application/zip", headers={
        **_PRIVATE, "Content-Disposition": f'attachment; filename="evidence-{run_id}.zip"',
    })
