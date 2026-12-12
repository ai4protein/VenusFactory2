"""Compatibility import. New callers use backend.scheduler.task_store."""
import sys

from backend.scheduler import task_store as _impl

sys.modules[__name__] = _impl
