"""Public scheduling API for the web service, agents and MCP tools.

Importing this module needs neither an HTTP server nor a model runtime.
"""
from .queue import (
    PROJECT, TERMINAL, JobQueue, QueueCancelled, check_execution_mode,
    current_slot_id, launch, process_token, resource_slot, run_in_slot, stop_process_tree,
)
from .task_store import LeaseLost, SubmissionConflict

__all__ = [
    "PROJECT", "TERMINAL", "JobQueue", "LeaseLost", "QueueCancelled",
    "SubmissionConflict", "check_execution_mode", "current_slot_id",
    "launch", "process_token", "resource_slot", "run_in_slot", "stop_process_tree",
]
