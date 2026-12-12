"""Compatibility import. New callers use backend.scheduler.worker_slots."""
import sys

from backend.scheduler import worker_slots as _impl

sys.modules[__name__] = _impl
