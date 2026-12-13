"""Authenticated session controls for persistent expert-team goals."""

import asyncio
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response, UploadFile, File
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from backend.web_v2.chat_api._hooks_runtime import _get_lock, _session_store
from backend.web_v2.chat_api._shared import _assert_session_access, _get_session_or_404, _redact_obj, _runtime_mode
from backend.web_v2.science_goals import GoalConflict, service
from backend.web_v2.online_access import AccessStore, online, require_local_scientist
from backend.web_v2.job_access import require_same_origin

router = APIRouter()


class GoalBudget(BaseModel):
    # Transport ceiling; ScienceGoalService additionally enforces each driver's limits.
    model_config = ConfigDict(extra="forbid")
    max_cycles: StrictInt = Field(default=4, ge=1, le=32)
    model_calls: StrictInt = Field(default=72, ge=1, le=768)
    tool_calls: StrictInt = Field(default=36, ge=1, le=384)
    wall_seconds: StrictInt = Field(default=2400, ge=1, le=28 * 86400)


class ExecutionSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    harness: str = Field(min_length=1, max_length=80)
    model_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,80}$")


class CreateGoal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{8,80}$")
    driver: str = "autonomous_research.v1"
    execution: ExecutionSelection | None = None
    parameters: dict[str, str] = Field(default_factory=dict)
    objective: str = Field(min_length=5, max_length=8000)
    budget: GoalBudget = Field(default_factory=GoalBudget)
    attachments: list[str] = Field(default_factory=list, max_length=32)


async def access(session_id, request):
    state = await _get_session_or_404(session_id)
    _assert_session_access(state, request)
    require_same_origin(request)
    return state


class LocalScientistBodyRoute(APIRoute):
    """Check disabled writes before FastAPI consumes JSON or multipart bodies."""

    def get_route_handler(self):
        handle = super().get_route_handler()

        async def handle_request(request: Request):
            if online():
                await access(request.path_params["session_id"], request)
                require_local_scientist()
            return await handle(request)

        return handle_request


local_body_routes = APIRouter(route_class=LocalScientistBodyRoute)


async def call(fn, *args):
    try:
        return _redact_obj(await asyncio.to_thread(fn, *args))
    except GoalConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(404, "Goal or configured research resource not found.") from exc
    except ValueError as exc:
        raise HTTPException(400, "Invalid goal configuration or changed evidence.") from exc
    except RuntimeError as exc:
        raise HTTPException(503, "Goal could not start; diagnostics retained on the research host.") from exc


@router.get("/science-goals/catalog")
async def catalog(response: Response, view: Literal["full", "composer"] = "full"):
    response.headers["Cache-Control"] = "no-store"
    return await call(service.catalog, view == "full")


@router.get("/sessions/{session_id}/science-goals")
async def list_goals(session_id: str, request: Request, response: Response):
    await access(session_id, request)
    response.headers["Cache-Control"] = "no-store"
    goals = await call(service.list, session_id)
    if _runtime_mode() != "local" and goals and all(g["status"] in {"completed","cancelled","budget_exhausted","failed"} and not g["worker_alive"] for g in goals):
        AccessStore().release_science("chat:" + session_id)
    return {"goals": goals}


@router.get("/sessions/{session_id}/science-goals/generated-steps")
async def generated_steps(session_id: str, case: str, request: Request, response: Response):
    await access(session_id, request)
    response.headers["Cache-Control"] = "no-store"
    return {"entries": await call(service.generated_steps, session_id, case)}


@local_body_routes.post("/sessions/{session_id}/science-goals/uploads")
async def upload_research_inputs(session_id: str, request: Request, files: list[UploadFile] = File(...)):
    await access(session_id, request)
    require_local_scientist()
    from backend.web_v2.research_files import save_inputs, MAX_BATCH
    from backend.web_v2.upload_limits import read_upload, preflight_uploads, upload_limit
    try:
        if not 1 <= len(files) <= 32:
            raise HTTPException(400, "Select up to 32 files")
        preflight_uploads(files)
        batch = []; total = 0
        for file in files:
            data = await read_upload(file); total += len(data)
            if upload_limit() is not None and total > MAX_BATCH:
                raise HTTPException(413, "Upload up to 80 MB per batch")
            batch.append((file.filename or "", data))
        return {"files": await call(save_inputs, service.session_folder(session_id), batch)}
    finally:
        for file in files:
            await file.close()


@local_body_routes.post("/sessions/{session_id}/science-goals")
async def create_goal(session_id: str, payload: CreateGoal, request: Request):
    await access(session_id, request)
    require_local_scientist()
    lock = await _get_lock(session_id)
    if lock.locked():
        raise HTTPException(409, "This session is running a conversation turn.")
    async with lock:
        state = await access(session_id, request)
        result = await call(
            service.create,
            session_id,
            payload.model_dump(exclude={"request_id"}, exclude_none=True),
            payload.request_id,
        )
        state["chat_mode"] = "science_expert"
        # Persist a human-readable goal in session history so it can be reopened.
        history = state.setdefault("history", [])
        if not any(x.get("science_goal_id") == result["id"] for x in history if isinstance(x, dict)):
            history.append({"role": "user", "content": payload.objective, "science_goal_id": result["id"]})
        await _session_store.save(session_id)
        return result


from agent.harness.interactions import InteractionResponse


class ResearchInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    interaction: InteractionResponse | None = None
    text: str = Field(default="", max_length=8000)
    plan: dict | None = None
    attachments: list[str] = Field(default_factory=list, max_length=32)


@local_body_routes.post("/sessions/{session_id}/science-goals/{goal_id}/input")
async def provide_input(session_id: str, goal_id: str, payload: ResearchInput, request: Request):
    await access(session_id, request)
    require_local_scientist()
    lock = await _get_lock(session_id)
    if lock.locked():
        raise HTTPException(409, "This session is busy.")
    async with lock:
        return await call(service.provide_input, session_id, goal_id, payload.text, payload.plan, payload.attachments, payload.interaction.model_dump() if payload.interaction else None)


router.include_router(local_body_routes)


@router.post("/sessions/{session_id}/science-goals/{goal_id}/{action}")
async def control_goal(
    session_id: str, goal_id: str, action: Literal["pause", "resume", "cancel", "publish"], request: Request
):
    await access(session_id, request)
    if action == "resume":
        require_local_scientist()
    lock = await _get_lock(session_id)
    if lock.locked():
        raise HTTPException(409, "This session is busy; retry after the current operation.")
    async with lock:
        await access(session_id, request)
        return await call(service.control, session_id, goal_id, action)


@router.get("/sessions/{session_id}/science-goals/{goal_id}/project")
async def download_project(session_id: str, goal_id: str, request: Request, format: Literal["zip", "report"] = "zip", include_working_files: bool = False):
    await access(session_id, request)
    from agent.science_goal import GoalStore
    from backend.web_v2.research_delivery import export_project, report
    from backend.web_v2.report_memory import local_editor
    from starlette.responses import StreamingResponse
    from utils.scoped_files import chunks
    try:
        folder, _, _ = service.metadata(session_id, goal_id)
        live = service.live(folder)
        if format == "zip" and live:
            raise HTTPException(409, "Pause the research before exporting its project")
        state = GoalStore(folder).read()
        editor = None
        if _runtime_mode() == "local" and not online():
            editor = local_editor(folder, goal_id, state["status"], live)
        headers = {"Cache-Control": "no-store", "Content-Disposition": f'attachment; filename="research-{goal_id}.{ "zip" if format == "zip" else "md" }"'}
        if format == "report":
            text = await asyncio.to_thread(report, state, folder, editor=editor)
            return Response(text, media_type="text/markdown", headers=headers)
        archive = await asyncio.to_thread(export_project, folder, state, include_working_files=include_working_files, editor=editor)
        return StreamingResponse(chunks(archive), media_type="application/zip", headers=headers)
    except FileNotFoundError as exc:
        raise HTTPException(404, "Research project not found") from exc
    except (ValueError, OSError) as exc:
        raise HTTPException(409, "Project files changed or are unavailable; retry after research stops") from exc
