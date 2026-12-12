"""Harness discovery is read-only; proposal tests use a temporary bare Git remote."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from scripts.harness import check_releases as releases


def test_deepseek_channels_and_withdrawals():
    files = [{"yanked": False}]
    versions = {"0.3.0a2": files, "0.2.0rc3": files, "0.2.0rc10": files, "0.4.0": [{"yanked": True}]}
    def inspect():
        return releases.check(releases.DEEPSEEK, "0.1.1rc1", lambda _: {"releases": versions})
    row = inspect()
    assert (row["candidate"], row["channels"]["preview"], row["status"]) == ("0.2.0rc10", "0.3.0a2", "update")
    versions["0.1.2"] = files
    assert inspect()["candidate"] == "0.1.2"
    versions.clear()
    assert inspect()["status"] == "no_eligible_release"


def test_discovery_outage_is_distinct_from_current_and_ahead():
    def outage(_):
        raise TimeoutError("timeout")
    assert releases.check("codex", "1.0.0", outage)["status"] == "upstream_error"
    load = lambda _: {"name": "@openai/codex", "version": "1.10.0"}
    assert [releases.check("codex", pin, load)["status"] for pin in ("1.2.0", "1.10.0", "2.0.0")] == [
        "update", "current", "ahead"]
    assert releases.check("codex", "1.0.0", lambda _: {"name": "@other/codex", "version": "9.0.0"})["status"] == "upstream_error"


def test_kimi_requires_matching_stable_cli_release_and_checksums():
    assets = [{"name": f"kimi-code-linux-{arch}.zip{suffix}"} for arch in ("arm64", "x64") for suffix in ("", ".sha256")]
    tag = {"tag_name": "@moonshot-ai/kimi-code@2.8.1", "assets": assets, "draft": False, "prerelease": False}
    seen = []
    def fake(url):
        seen.append(url)
        if url.startswith("https://registry.npmjs.org/"):
            return {"name": "@moonshot-ai/kimi-code", "version": "2.8.1"}
        return tag
    assert releases.check("kimi-code", "0.19.2", fake)["candidate"] == "2.8.1"
    assert seen[-1].startswith("https://api.github.com/repos/MoonshotAI/kimi-code/releases/tags/")
    tag["prerelease"] = True
    assert releases.check("kimi-code", "0.19.2", fake)["status"] == "upstream_error"
    tag["prerelease"] = False
    assets.pop()
    assert releases.check("kimi-code", "0.19.2", fake)["status"] == "upstream_error"


@pytest.mark.parametrize("bad", ["0.0.1", "1.0.0", "2.0.0a2", "2.0.0-canary", "../../main", "2.0.0\nexport"])
def test_pin_rejects_unapproved_or_non_upgrade(tmp_path, bad):
    p = tmp_path / "pins.json"
    p.write_text('{"codex":"1.0.0"}\n')
    with pytest.raises(ValueError):
        releases.replace_pin(p, "codex", bad)
    assert p.read_text() == '{"codex":"1.0.0"}\n'


def test_propose_preserves_reviews_and_resumes_failed_pr_creation(tmp_path):
    remote = tmp_path / "remote.git"
    repo = tmp_path / "checkout"
    repo.mkdir()
    env = dict(os.environ, DEFAULT_BRANCH="main", GITHUB_REPOSITORY="example/project", GITHUB_RUN_ID="1",
               GITHUB_SERVER_URL="https://example.invalid", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_CONFIG_NOSYSTEM="1", GIT_ALLOW_PROTOCOL="file", PATH=str(tmp_path) + os.pathsep + os.environ["PATH"])
    def cmd(*args, **kw):
        return subprocess.run(args, cwd=repo, env=env, capture_output=True, text=True, timeout=20, **kw)
    cmd("git", "init", "--bare", "-b", "main", str(remote), check=True)
    cmd("git", "init", "-b", "main", check=True)
    cmd("git", "remote", "add", "origin", str(remote), check=True)
    pins = repo / "configs/harness/versions.json"
    pins.parent.mkdir(parents=True)
    pins.write_text('{"codex":"1.0.0","kimi-code":"0.19.2"}\n')
    cmd("git", "add", ".", check=True)
    cmd("git","-c","user.name=test","-c","user.email=test@example.invalid","commit","-m","base",check=True)
    cmd("git","push","origin","HEAD:main",check=True)
    initial = cmd("git","rev-parse","HEAD",check=True).stdout.strip()
    fake = tmp_path / "gh"
    fake.write_text("#!/bin/sh\ncase \"$1/$2\" in\npr/list) echo \"${REVIEW:-[]}\";;\n"
                    "api/--paginate) echo \"$SIBLING\";;\npr/create) exit \"${ERROR:-0}\";;\n*) exit 55;;\nesac\n".replace("\\$", "$"))
    fake.chmod(0o755)
    command = [sys.executable, str(releases.ROOT / "scripts/harness/open_update_pr.py"), "codex", "1.1.0", "1.0.0"]
    env["SIBLING"] = "automation/harness/codex/1.0.1"
    assert "remains open" in cmd(*command, check=True).stdout
    env["SIBLING"] = ""
    env["REVIEW"] = '[{"isCrossRepository":false}]'
    assert "already exists" in cmd(*command, check=True).stdout
    env["REVIEW"] = "[]"
    env["ERROR"] = "2"
    assert cmd(*command).returncode != 0
    ref = "refs/heads/automation/harness/codex/1.1.0"
    def tip():
        return cmd("git","--git-dir",str(remote),"rev-parse",ref,check=True).stdout
    # A fresh failed proposal must not leave an orphan. If a previous run
    # already created the exact proposal, it belongs to that run even on error.
    assert not cmd("git", "ls-remote", "--heads", "origin", ref, check=True).stdout
    cmd("git", "push", "origin", "HEAD:" + ref, check=True)
    created = tip()
    cmd("git", "checkout", "--detach", initial, check=True)
    assert cmd(*command).returncode != 0
    assert tip() == created
    env["ERROR"] = "0"
    cmd(*command, check=True)
    assert tip() == created
    remote_pins = json.loads(cmd("git","--git-dir",str(remote),"show",ref+":configs/harness/versions.json",check=True).stdout)
    assert remote_pins == {"codex":"1.1.0","kimi-code":"0.19.2"}
    cmd("git","checkout","--detach",created.strip(),check=True)
    (repo/"notes").write_text("reviewer's additions")
    cmd("git","add","notes",check=True)
    cmd("git","-c","user.name=reviewer","-c","user.email=test@example.invalid","commit","-m","review",check=True)
    cmd("git","push","origin","HEAD:"+ref,check=True)
    human = tip()
    cmd("git","checkout","--detach",initial,check=True)
    result = cmd(*command)
    assert result.returncode != 0 and "manual review" in result.stderr
    assert tip() == human


@pytest.mark.parametrize("review,active", [(True, False), (False, True)])
def test_ambiguous_creation_preserves_a_reviewed_or_referenced_branch(monkeypatch, review, active):
    monkeypatch.syspath_prepend(str(releases.ROOT / "scripts/harness"))
    from scripts.harness import open_update_pr as proposals

    branch = "automation/harness/codex/1.1.0"
    monkeypatch.setattr(proposals, "has_review", lambda *_: review)
    monkeypatch.setattr(proposals, "active_refs", lambda _: {branch} if active else set())
    monkeypatch.setattr(proposals, "run", lambda *_: pytest.fail("should not push"))
    proposals.rollback_new_branch("example/project", branch, "a" * 40)
