"""Lifecycle for the optional Kimi server. Native harness selection is independent."""

import os

from logger import get_logger

logger = get_logger(__name__)


def _configure_mcp():
    from agent.kimi_mcp_config import ensure_registered
    port = int(os.getenv("MCP_HTTP_PORT", "8080"))
    ensure_registered(mcp_url=f"http://127.0.0.1:{port}/mcp")


async def start_legacy_kimi(mode: str) -> bool:
    """Start approval processing only for a healthy daemon or a running pool."""
    from agent import kimi_daemon

    if mode == "local" and not kimi_daemon.can_start():
        logger.info("Optional local Kimi server is not installed")
        return False
    try:
        _configure_mcp()
    except Exception:
        logger.exception("Failed to register the Kimi MCP endpoint")
    try:
        if mode == "online":
            from agent.kimi_session_pool import get_pool
            await get_pool().start_gc()
        else:
            await kimi_daemon.start_daemon()
    except Exception:
        logger.exception("Optional Kimi service startup failed")
        return False
    try:
        from agent.kimi_approval_worker import start_worker
        await start_worker()
    except Exception:
        logger.exception("Kimi approval worker unavailable, per-stream approvals still active")
    return True


async def stop_legacy_kimi(mode: str) -> None:
    try:
        from agent.kimi_approval_worker import stop_worker
        await stop_worker()
    except Exception:
        logger.exception("Failed to stop Kimi approval worker")
    try:
        if mode == "online":
            from agent.kimi_session_pool import get_pool
            await get_pool().shutdown_all()
        else:
            from agent.kimi_daemon import stop_daemon
            await stop_daemon()
    except Exception:
        logger.exception("Failed to shut down Kimi service")
