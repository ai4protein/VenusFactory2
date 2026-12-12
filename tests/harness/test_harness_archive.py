"""Archived verifiers must remain byte-compatible and lazily importable."""
import hashlib
import importlib
import subprocess
import sys
from pathlib import Path

import pytest

from agent import harness


@pytest.mark.parametrize("audit,folder", [
    ("native", "_legacy_native_v2"),
    ("critic", "_legacy_pre_critic_repair"),
    ("phase", "_legacy_pre_phase_contract"),
    ("claude", "_legacy_pre_claude"),
    ("tool", "_legacy_pre_tool_policy"),
])
def test_historical_capsule_integrity(audit, folder):
    loader = importlib.import_module(f"agent.harness.historical_{audit}_audit")
    expected = loader.PINNED_SOURCES if audit == "native" else loader.PINNED
    root = harness._SNAPSHOT_ROOT / folder
    assert not root.is_symlink()
    actual = {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in root.rglob("*.py")
    }
    assert actual == expected
    module = importlib.import_module("agent.harness." + folder)
    assert Path(module.__file__).parent == root


@pytest.mark.parametrize("name", ["contracts", "events"])
def test_v4_direct_module_compatibility(name):
    from agent.harness.native_expert_audit import LEGACY_V4_SOURCES

    path = harness._SNAPSHOT_ROOT / f"_legacy_v4_{name}.py"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == LEGACY_V4_SOURCES[f"{name}.py"]
    assert Path(importlib.import_module(f"agent.harness._legacy_v4_{name}").__file__) == path


def test_live_registry_does_not_import_archived_verifiers():
    # Git leaves ignored __pycache__ directories behind on existing deployments.
    active = Path(harness.__file__).parent
    assert not list(active.glob("_legacy*.py"))
    assert not list(active.glob("_legacy*/**/*.py"))
    subprocess.run([sys.executable, "-c", """
import sys
sys.path.insert(0, sys.argv[1])
from agent.harness import builtin_registry
assert not any(name.startswith("agent.harness._legacy") for name in sys.modules)
""", str(Path(harness.__file__).resolve().parents[2])], check=True, timeout=20)


def test_archive_rejects_symlink_before_import(tmp_path, monkeypatch):
    from agent.harness import archive_verifier

    folder = "_legacy_example"
    (tmp_path / folder).symlink_to(harness._SNAPSHOT_ROOT / "_legacy_native_v2", target_is_directory=True)
    monkeypatch.setattr(archive_verifier, "_SNAPSHOT_ROOT", tmp_path)
    with pytest.raises(ValueError, match="Missing historical"):
        archive_verifier.verified_auditor(folder, {}, lambda p: pytest.fail("read outside archive"))
