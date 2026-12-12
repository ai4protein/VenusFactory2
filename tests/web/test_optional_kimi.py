"""Optional Kimi startup must not block unrelated models or poll absent services."""
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from agent import kimi_daemon as daemon
from backend.web_v2 import models_api


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    monkeypatch.setenv("WEBUI_V2_MODE", "local")
    monkeypatch.setenv("KIMI_BIN", str(tmp_path / "missing-kimi"))
    monkeypatch.delenv("KIMI_EXTERNAL", raising=False)
    monkeypatch.setattr(models_api, "_KIMI_READY_CACHE", {"ts": 0., "ready": False, "reason": ""})


@pytest.mark.asyncio
async def test_absent_local_daemon_skips_http_probe(monkeypatch):
    def forbidden(*a, **kw):
        pytest.fail("A missing optional daemon must not cause a network probe")
    monkeypatch.setattr(models_api.httpx, "AsyncClient", forbidden)
    ready, reason = await models_api._kimi_ready_status()
    assert not ready and reason and "missing-kimi" not in reason


@pytest.mark.asyncio
async def test_missing_online_binary_does_not_expose_install_paths(monkeypatch):
    monkeypatch.setenv("WEBUI_V2_MODE", "online")
    ready, reason = await models_api._kimi_ready_status()
    assert not ready and reason and "missing-kimi" not in reason


@pytest.mark.asyncio
async def test_non_kimi_catalog_never_waits_for_optional_daemon(monkeypatch):
    probe = AsyncMock(return_value=(True, ""))
    monkeypatch.setattr(models_api, "_kimi_ready_status", probe)
    monkeypatch.setattr(models_api, "list_models", lambda: iter([
        SimpleNamespace(to_public_dict=lambda: {"engine":"graph", "id":"fixture"}),
    ]))
    monkeypatch.setattr(models_api, "_runtime_mode", lambda: "online")
    monkeypatch.setattr(models_api, "get_expert_model_id", lambda: "fixture")
    monkeypatch.setattr(models_api, "list_user_key_providers", lambda: {})
    monkeypatch.setattr(models_api, "runtime_model_public_fields", lambda: {})
    assert (await models_api.list_all_models())["models"] == [{"engine":"graph", "id":"fixture"}]
    probe.assert_not_awaited()


def test_daemon_detection_matches_child_path(tmp_path, monkeypatch):
    assert not daemon.can_start()
    monkeypatch.setenv("KIMI_EXTERNAL", "1")
    assert daemon.can_start()
    monkeypatch.delenv("KIMI_EXTERNAL")
    monkeypatch.setenv("KIMI_BIN", "kimi-local-fixture")
    monkeypatch.setenv("KIMI_RUNTIME_PYTHON_BIN", str(tmp_path))
    fixture = tmp_path / "kimi-local-fixture"
    fixture.write_text("#!/bin/sh\nexit 0\n")
    assert not daemon.can_start()
    fixture.chmod(0o700)
    assert daemon.can_start()


@pytest.mark.asyncio
async def test_exited_daemon_is_not_reported_as_running(monkeypatch):
    test_daemon = daemon.KimiDaemon()
    test_daemon._proc = SimpleNamespace(returncode=1)
    monkeypatch.setattr(daemon.httpx, "AsyncClient",
                        lambda **kw: SimpleNamespace())
    with pytest.raises(RuntimeError, match="exited"):
        await test_daemon._wait_healthy(timeout=1)


@pytest.mark.asyncio
async def test_approval_worker_requires_live_provider(monkeypatch):
    from agent import kimi_approval_worker
    from backend.web_v2.kimi_lifecycle import start_legacy_kimi
    monkeypatch.setattr("backend.web_v2.kimi_lifecycle._configure_mcp", lambda: None)
    approvals = AsyncMock()
    launch = AsyncMock(side_effect=RuntimeError("fixture unavailable"))
    monkeypatch.setattr(kimi_approval_worker, "start_worker", approvals)
    monkeypatch.setattr(daemon, "start_daemon", launch)
    await start_legacy_kimi("local")
    launch.assert_not_awaited()
    approvals.assert_not_awaited()
    monkeypatch.setenv("KIMI_EXTERNAL", "1")
    await start_legacy_kimi("local")
    launch.assert_awaited_once()
    approvals.assert_not_awaited()
    launch.side_effect = None
    await start_legacy_kimi("local")
    approvals.assert_awaited_once()
