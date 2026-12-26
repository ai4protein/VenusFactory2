"""chat_api package: assembles sub-routers into a single APIRouter named ``router``.

External entry point. Imported by:

* ``backend/api_server.py`` -> ``from backend.web_v2.chat_api import router``
* ``backend/api_server.py`` -> ``getattr(chat_api_module, "_session_store")`` /
  ``_SESSION_IDLE_TTL_HOURS`` (process-startup TTL cleanup task)
* ``backend/web_v2/workspace_api.py`` -> ``chat_scope.get_visible_session_ids(...)``

Backwards-compatibility note: the symbols re-exported below MUST keep their
names so the call sites above continue to work without modification.
"""
from fastapi import APIRouter

from backend.web_v2.chat_api._hooks_runtime import (
    _HOOK_BG_TASKS,
    _SESSION_CANCEL_FLAGS,
    _SESSION_DB_PATH,
    _SESSION_IDLE_TTL_HOURS,
    _SESSION_LOCKS,
    _SESSIONS_GUARD,
    _dispatch_hook,
    _session_store,
)
from backend.web_v2.chat_api._shared import get_visible_session_ids
from backend.web_v2.chat_api.agent_controls import router as agent_controls_router
from backend.web_v2.chat_api.attachments import router as attachments_router
from backend.web_v2.chat_api.export import router as export_router
from backend.web_v2.chat_api.feedback import router as feedback_router
from backend.web_v2.chat_api.interactive import router as interactive_router
from backend.web_v2.chat_api.messages import router as messages_router
from backend.web_v2.chat_api.quota import router as quota_router
from backend.web_v2.chat_api.session_files import router as session_files_router
from backend.web_v2.chat_api.sessions import router as sessions_router
from backend.web_v2.chat_api.science_goals import router as science_goals_router
from backend.web_v2.evidence_api import router as evidence_router

router = APIRouter(prefix="/api/chat", tags=["chat-v2"])
for _sub in (
    sessions_router,
    session_files_router,
    science_goals_router,
    evidence_router,
    attachments_router,
    messages_router,
    interactive_router,
    agent_controls_router,
    quota_router,
    feedback_router,
    export_router,
):
    router.include_router(_sub)

__all__ = [
    "router",
    # Re-exported for api_server.py / workspace_api.py / external compatibility.
    "_session_store",
    "_SESSION_DB_PATH",
    "_SESSION_IDLE_TTL_HOURS",
    "_SESSION_LOCKS",
    "_SESSION_CANCEL_FLAGS",
    "_SESSIONS_GUARD",
    "_HOOK_BG_TASKS",
    "_dispatch_hook",
    "get_visible_session_ids",
]
