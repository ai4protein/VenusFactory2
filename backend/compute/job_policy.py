"""Deployment and application hooks invoked at worker lifecycle boundaries.

Imports stay local so an ordinary slot acquisition never loads the application.
"""
import json
import logging
import os
import re
from pathlib import Path


def check_scientist_mode(environment):
    from backend.scheduler import QueueCancelled
    from backend.web_v2.online_access import SCIENTIST_LOCAL_ONLY, online

    if online() or environment.get("WEBUI_V2_MODE", "").strip().lower() == "online":
        raise QueueCancelled(SCIENTIST_LOCAL_ONLY)


def authorize_tool(metadata):
    if metadata.get("capability_tool"):
        from mcp_tools.tools.capability_policy import CapabilityStore

        CapabilityStore().assert_call(metadata["capability_tool"], metadata.get("capability_arguments", {}))


def record_worker(metadata):
    if metadata.get("goal_folder"):
        from backend.web_v2.science_goals import process_identity

        record = Path(metadata["goal_folder"]) / "worker.json"
        temp = record.with_suffix(".tmp")
        temp.write_text(json.dumps(process_identity(os.getpid())))
        os.replace(temp, record)


def completion_status(metadata):
    """A successful process may have stopped at a research checkpoint."""
    folder = metadata.get("goal_folder")
    if folder and (Path(folder) / "goal.json").is_file():
        from agent.science_goal import GoalStore

        state = GoalStore(Path(folder)).read()["status"]
        if state in {"paused", "waiting_for_input", "interrupted", "cancelled"}:
            return state, state.replace("_", " ").capitalize()
        if state != "completed":
            return "failed", "Research stopped: " + state.replace("_", " ")
    return "completed", "Completed"


def release_quota(metadata):
    if metadata.get("quota_scope"):
        from backend.web_v2.online_access import AccessStore

        AccessStore().release_science(metadata["quota_scope"])


def discard_tool_input(root, dispatch):
    """Remove only a scheduler-created MCP input after the terminal write commits."""
    try:
        command = json.loads(dispatch)["command"]
        if (not isinstance(command, list) or len(command) != 5 or
                command[1:4] != ["-u", "-m", "mcp_tools.scheduler.worker"]):
            return
        path = Path(command[-1])
        if path.parent != root / "mcp-inputs" or not re.fullmatch(r"[a-f0-9]{32}\.json", path.name):
            return
        # Do not resolve through a replaced directory or follow a file symlink.
        folder = os.open(path.parent, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY)
        try:
            os.unlink(path.name, dir_fd=folder)
        finally:
            os.close(folder)
    except FileNotFoundError:
        pass  # The normal worker removes its input on exit.
    except (ValueError, TypeError, KeyError, OSError):
        logging.getLogger(__name__).warning("Could not release a private tool input")
