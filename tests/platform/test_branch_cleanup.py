"""Branch cleanup policy. All GitHub responses and remotes are local fixtures."""
from copy import deepcopy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace

import pytest


SCRIPT = Path(__file__).resolve().parents[2] / ".github/scripts/cleanup_branches.py"
spec = importlib.util.spec_from_file_location("cleanup", SCRIPT)
cleanup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cleanup)
REPO = "sample/project"
TIP = "a" * 40


def pull(name="fix/selection", sha=TIP, number=1):
    def side(ref):
        return {"ref": ref, "repo": {"full_name": REPO}, "sha": sha}

    return {"head": side(name), "base": side("main"), "state": "closed", "number": number,
            "merged": True, "merged_at": "2026-01-01", "commits": 2}


def live(pr):
    head = pr["head"]
    return {"name": head["ref"], "commit": {"sha": head["sha"]}, "protected": False}


@pytest.fixture
def job(tmp_path, monkeypatch):
    pr = pull()
    path = tmp_path / "event.json"
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(path))
    monkeypatch.setenv("GITHUB_EVENT_NAME", "schedule")
    monkeypatch.setenv("GITHUB_REPOSITORY", REPO)
    monkeypatch.setenv("DEFAULT_BRANCH", "main")
    data = SimpleNamespace(closed=[deepcopy(pr)], current={1: pr}, live=[live(pr)],
                           opened=[], pushed=[], history=[], default="main")

    def api(endpoint, *, paged=False):
        if endpoint.endswith("/branches?per_page=100"):
            assert paged
            return data.live
        if "/pulls?state=all&head=" in endpoint:
            assert "sample%3Afix%2Fselection" in endpoint
            return data.history
        if "/pulls?state=closed" in endpoint:
            assert not paged and "base=main" in endpoint and "per_page=100" in endpoint
            return data.closed
        if "/pulls?state=open" in endpoint:
            assert paged and "base=" not in endpoint
            return data.opened
        if endpoint == "repos/" + REPO:
            return {"default_branch": data.default}
        if "/commits/" in endpoint:
            return data.commit
        return data.current[int(endpoint.rsplit("/", 1)[1])]

    monkeypatch.setattr(cleanup, "api", api)
    monkeypatch.setattr(cleanup, "subprocess", SimpleNamespace(run=lambda args, **kw: data.pushed.append(args)))
    return data


def test_api_flattens_all_pages_and_rejects_invalid_input(monkeypatch):
    seen = []

    def call(args, **kwargs):
        seen.append(args)
        return "[[1,2],[3]]" if len(seen) == 1 else "{}"

    monkeypatch.setattr(cleanup, "subprocess", SimpleNamespace(check_output=call))
    assert cleanup.api("repos/sample/project/pulls", paged=True) == [1, 2, 3]
    assert seen[0][-2:] == ["--paginate", "--slurp"]
    with pytest.raises(ValueError):
        cleanup.api("repos/sample/project/pulls", paged=True)


@pytest.mark.parametrize("event", ["pull_request", "pull_request_target", "other"])
def test_untrusted_events_never_read_or_write_repository(job, monkeypatch, event):
    monkeypatch.setenv("GITHUB_EVENT_NAME", event)
    monkeypatch.setattr(cleanup, "api", lambda *args, **kwargs: pytest.fail("unexpected API request"))
    cleanup.main()
    assert not job.pushed


def test_stale_snapshot_with_reused_name_cannot_delete_new_head(job):
    job.current[1]["head"]["sha"] = "b" * 40
    job.live = [live(job.current[1])]
    cleanup.main()
    assert not job.pushed


def test_merged_pull_uses_exact_sha(job):
    cleanup.main()
    assert job.pushed == [["git", "push", "--atomic", f"--force-with-lease=refs/heads/fix/selection:{TIP}",
                           "https://github.com/sample/project.git", ":refs/heads/fix/selection"]]


@pytest.mark.parametrize("case", ["fork", "deleted", "reopened", "moved", "protected", "new_commit",
                                  "unmerged", "active_head", "active_base", "different_base"])
def test_event_cannot_remove_unrelated_or_active_work(job, case):
    pr = job.current[1]
    if case == "fork":
        pr["head"]["repo"]["full_name"] = "other/project"
    elif case == "deleted":
        job.live.clear()
    elif case == "reopened":
        pr["state"] = "open"
    elif case == "moved":
        pr["head"]["sha"] = "b" * 40
    elif case == "protected":
        job.live[0]["protected"] = True
    elif case == "new_commit":
        job.live[0]["commit"]["sha"] = "b" * 40
    elif case == "unmerged":
        pr.update(merged=False, merged_at=None)
    elif case == "different_base":
        pr["base"]["ref"] = "release"
    else:
        other = pull(name="feature/different")
        other[case.split("_")[1]]["ref"] = pr["head"]["ref"]
        job.opened.append(other)
    cleanup.main()
    assert not job.pushed


@pytest.mark.parametrize("branch", ["main", "release/stable", "production", "fix/unsafe:target"])
def test_only_temporary_prefixes(branch):
    assert cleanup.candidate(pull(branch), REPO, "main") is None
    assert cleanup.candidate(pull("fix/default"), REPO, "fix/default") is None


@pytest.mark.parametrize("prefix,actor", [("dependabot/", "dependabot[bot]"),
                                          ("automation/harness/", "github-actions[bot]")])
def test_closed_bot_proposals_cannot_discard_human_commits(job, monkeypatch, prefix, actor):
    monkeypatch.setenv("GITHUB_EVENT_NAME", "schedule")
    pr = pull(name=prefix + "tool/1.2")
    bot = {"type": "Bot", "login": actor}
    pr.update(merged=False, merged_at=None, user=bot, commits=1)
    job.current[1] = pr
    job.closed = [pr, pull(name="feature/gone", number=2)]
    job.live = [live(pr)]
    job.commit = {"author": bot, "committer": bot, "sha": TIP, "parents": [{}]}
    for field, key, value in [(pr, "commits", 2), (pr, "user", {"login": "human"}),
                              (job.commit, "author", None), (job.commit, "committer", {"login": "human"}),
                              (job.commit, "parents", [{}, {}])]:
        old = field[key]
        field[key] = value
        cleanup.main()
        assert not job.pushed
        field[key] = old
    cleanup.main()
    assert job.pushed[0][-1] == ":refs/heads/" + pr["head"]["ref"]


def test_invalid_responses_fail_closed(job):
    job.default = "trunk"
    with pytest.raises(RuntimeError):
        cleanup.main()
    job.default = "main"
    job.opened = [{}]
    with pytest.raises(KeyError):
        cleanup.main()
    assert not job.pushed


def test_real_git_lease_and_atomicity(job, tmp_path, monkeypatch):
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    monkeypatch.setenv("GIT_ALLOW_PROTOCOL", "file")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.chdir(tmp_path)
    remote = tmp_path / "remote.git"

    def git(*args):
        return subprocess.check_output(["git", *args], text=True, stderr=subprocess.PIPE).strip()

    git("init", "--bare", str(remote))
    git("init")
    for n in (1, 2):
        git("-c", "user.name=fixture", "-c", "user.email=test@example.invalid", "commit", "--allow-empty", "-m", str(n))
    old = git("rev-parse", "HEAD~1")
    git("push", str(remote), old + ":refs/heads/fix/a", "HEAD:refs/heads/fix/b")
    job.closed = [pull("fix/a", old, 1), pull("fix/b", old, 2)]
    job.current = {pr["number"]: pr for pr in job.closed}
    job.live = [live(pr) for pr in job.closed]

    def push(args, **kwargs):
        local = [str(remote) if arg == "https://github.com/sample/project.git" else arg for arg in args]
        return subprocess.run(local, capture_output=True, **kwargs)

    monkeypatch.setattr(cleanup.subprocess, "run", push)
    with pytest.raises(subprocess.CalledProcessError):
        cleanup.main()
    assert len(git("ls-remote", "--heads", str(remote)).splitlines()) == 2
    job.closed.pop()
    cleanup.main()
    assert git("ls-remote", "--heads", str(remote)) == git("rev-parse", "HEAD") + "\trefs/heads/fix/b"


@pytest.mark.parametrize("case", ["merged", "wrong_repo", "wrong_branch", "forced", "outdated",
                                  "already_reachable", "advanced", "has_pr", "other_pr", "protected"])
def test_direct_merge_only_removes_fresh_unreviewed_heads(job, monkeypatch, case):
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    job.closed = []
    event = {"repository": {"full_name": REPO}, "ref": "refs/heads/main", "after": TIP,
             "forced": False, "created": False, "deleted": False, "commits": [{"id": TIP}]}
    monkeypatch.setenv("GITHUB_SHA", TIP)
    job.live.extend([live(pull("release/stable")), live(pull("dependabot/x")), live(pull("main"))])
    if case == "wrong_repo":
        event["repository"]["full_name"] = "someone/fork"
    elif case == "wrong_branch":
        event["ref"] = "refs/heads/release"
    elif case == "forced":
        event["forced"] = True
    elif case == "outdated":
        monkeypatch.setenv("GITHUB_SHA", "f" * 40)
    elif case == "already_reachable":
        event["commits"] = []
    elif case == "advanced":
        job.live[0]["commit"]["sha"] = "c" * 40
    elif case == "has_pr":
        job.history = [pull()]
    elif case == "other_pr":
        job.opened.append(pull())
    elif case == "protected":
        job.live[0]["protected"] = True
    path = Path(os.environ["GITHUB_EVENT_PATH"])
    path.write_text(json.dumps(event))
    cleanup.main()
    if case == "merged":
        assert len(job.pushed) == 1
        assert [a for a in job.pushed[0] if a.startswith(":refs/")] == [":refs/heads/fix/selection"]
    else:
        assert not job.pushed


@pytest.mark.parametrize("case", ["squash", "wrong_branch", "forced", "outdated", "created", "deleted"])
def test_only_trusted_main_push_can_sweep_closed_pulls(job, monkeypatch, case):
    # The squash commit is different from the reviewed branch tip.
    squash = "c" * 40
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    monkeypatch.setenv("GITHUB_SHA", squash)
    event = {"repository": {"full_name": REPO}, "ref": "refs/heads/main", "after": squash,
             "forced": False, "created": False, "deleted": False, "commits": [{"id": squash}]}
    if case == "wrong_branch":
        event["ref"] = "refs/heads/release"
    elif case == "outdated":
        monkeypatch.setenv("GITHUB_SHA", TIP)
    elif case != "squash":
        event[case] = True
    Path(os.environ["GITHUB_EVENT_PATH"]).write_text(json.dumps(event))
    cleanup.main()
    if case == "squash":
        assert len(job.pushed) == 1
        assert f"--force-with-lease=refs/heads/fix/selection:{TIP}" in job.pushed[0]
    else:
        assert not job.pushed
