"""Compatibility import. New callers use backend.scheduler.worker_pool."""
import sys

from backend.scheduler import worker_pool as _impl

if __name__ == "__main__":
    _impl.main()
else:
    sys.modules[__name__] = _impl
