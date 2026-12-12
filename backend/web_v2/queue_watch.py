"""Compatibility import. New callers use backend.scheduler.queue_watch."""
import sys

from backend.scheduler import queue_watch as _impl

sys.modules[__name__] = _impl
