import json
from pathlib import Path

import pytest

from agent.harness.installation import default_runtimes
from agent.harness.runtime_binding import PIN_ENV, bind_goal, bind_runtime


def test_goal_pins_actual_executable_across_switch_and_restart(tmp_path, native_harness_paths, monkeypatch):
    old, new = native_harness_paths("1.2.3"), native_harness_paths("2.1.0")
    current = tmp_path / "current"
    current.symlink_to(old["kimi_bin"])
    goal = tmp_path / "sample"
    goal.mkdir()
    profile = {"definition": {"profile": {"harness": "expert-kimi-code"}}, "definition_sha256": "digest"}
    pinned = bind_goal(tmp_path, goal, profile, {"kimi_bin": str(current)})
    current.unlink()
    current.symlink_to(new["kimi_bin"])
    assert pinned["paths"]["kimi_bin"] == old["kimi_bin"]
    assert bind_goal(tmp_path, goal, profile, {"kimi_bin": str(current)}) == pinned
    other = tmp_path / "next-goal"
    other.mkdir()
    assert bind_goal(tmp_path, other, profile, {"kimi_bin": str(current)})["version"] == "2.1.0"
    monkeypatch.setenv("VENUS_KIMI_BIN", str(current))
    monkeypatch.setenv(PIN_ENV, json.dumps(pinned))
    assert default_runtimes(tmp_path)["kimi_bin"] == old["kimi_bin"]
    marker = tmp_path / "unexpected-version-probe"
    Path(old["kimi_bin"]).write_text(f"#!/bin/sh\ntouch {marker}\necho 1.2.3\n")
    with pytest.raises(ValueError, match="Pinned Harness has changed"):
        default_runtimes(tmp_path)
    assert not marker.exists()
    assert not list(goal.iterdir())


def test_sdk_and_bundled_executable_are_pinned_together(native_harness_paths):
    old, new = native_harness_paths("1.1.0"), native_harness_paths("2.0.0")
    frozen = bind_runtime("expert-deepseek-harness", old)
    assert bind_runtime("deepseek-harness", new, frozen) == frozen
    with pytest.raises(ValueError, match="matching DeepSeek"):
        bind_runtime("deepseek-harness", {**old, "dsh_bin": new["dsh_bin"]})
    Path(old["dsh_site"], "deepseek_harness/__init__.py").write_text("# newer SDK")
    with pytest.raises(ValueError, match="Pinned Harness has changed"):
        bind_runtime("expert-deepseek-harness", old, frozen)
