import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

@pytest.fixture
def isolated_scientist_queue(tmp_path, monkeypatch):
    """Run detached Scientist jobs in the test's own worker pool and state."""
    monkeypatch.setenv("WEBUI_V2_MODE", "local")
    monkeypatch.setenv("VENUS_JOB_QUEUE_ROOT", str(tmp_path / "queue"))
    monkeypatch.setenv("VENUS_RUNTIME_ROOT", str(tmp_path / "runtime"))
    monkeypatch.setenv("VENUS_ACCESS_DB", str(tmp_path / "access.sqlite3"))
    monkeypatch.setenv("VENUS_USAGE_DB", str(tmp_path / "usage.sqlite3"))
    monkeypatch.setenv("VENUS_WORKER_AUTOSTART", "1")
    monkeypatch.setenv("VENUS_WORKER_IDLE_TIMEOUT", "2")
