"""Process identities used by both the supervisor and cluster cleanup."""
WORKER_MODULE = "backend.scheduler.worker_pool"
_PREVIOUS_MODULE = "backend.web_v2.worker_pool"


def matches_supervisor(argv: list[bytes], namespace: str) -> bool:
    """Match the complete -m invocation, including pre-migration supervisors."""
    args = argv[:-1] if argv and not argv[-1] else argv
    for module in (WORKER_MODULE, _PREVIOUS_MODULE):
        expected = [b"-m", module.encode(), b"supervise", namespace.encode()]
        if args[-len(expected):] == expected:
            return True
    return False
