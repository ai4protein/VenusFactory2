"""Compatibility import. New callers use backend.scheduler.queue."""
import sys

from backend.scheduler import queue as _impl

sys.modules[__name__] = _impl
