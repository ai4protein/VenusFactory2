"""Compatibility import. New callers use backend.compute.admission."""
import sys

from backend.compute import admission as _impl

sys.modules[__name__] = _impl
