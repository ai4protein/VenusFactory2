"""Remove only unchanged temporary PR heads in this repository."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import quote


TEMPORARY = ("codex/", "feat/", "feature/", "fix/", "bugfix/", "hotfix/",
             "refactor/", "chore/", "docs/", "test/", "ci/", "perf/")
BOTS = {"dependabot/": "dependabot[bot]", "automation/harness/": "github-actions[bot]"}


def api(path, *, paged=False):
    command = ["gh", "api", path]
    if paged:
        command += ["--paginate", "--slurp"]
    response = json.loads(subprocess.check_output(command, text=True, timeout=60))
    if not paged:
        return response
    if not isinstance(response, list) or not response or not all(isinstance(page, list) for page in response):
        raise ValueError("Incomplete GitHub list response")
    return [item for page in response for item in page]


def candidate(pr, repo, default):
    head, base = pr["head"], pr["base"]
    name, sha = head["ref"], head["sha"]
    if (pr["state"] != "closed" or base["ref"] != default or name == default
            or any((side.get("repo") or {}).get("full_name") != repo for side in (head, base))
            or not name.startswith((*TEMPORARY, *BOTS))
            or not re.fullmatch(r"[A-Za-z0-9._/-]+", name)
            or not re.fullmatch(r"[0-9a-f]{40}", sha)):
        return None
    return name, sha


def disposable(pr, endpoint):
    if pr["merged"] is True:
        return bool(pr["merged_at"])
    # An unmerged branch can contain work worth retaining, even in a bot namespace.
    name = pr["head"]["ref"]
    bot = next((actor for prefix, actor in BOTS.items() if name.startswith(prefix)), None)
    if (not bot or pr["merged"] is not False or pr["merged_at"] is not None
            or pr["commits"] != 1 or pr["user"]["login"] != bot or pr["user"]["type"] != "Bot"):
        return False
    sha = pr["head"]["sha"]
    commit = api(f"{endpoint}/commits/{sha}")
    author = commit["author"] or {}
    return (commit["sha"] == sha and len(commit["parents"]) == 1
            and author.get("login") == bot and author.get("type") == "Bot"
            and (commit["committer"] or {}).get("login") in (bot, "web-flow"))


def direct_merges(payload, repo, default, live):
    """Accept only new commits from this default-branch push, never old ancestors."""
    if (payload["repository"]["full_name"] != repo or payload["ref"] != "refs/heads/" + default
            or any(payload[k] is not False for k in ("forced", "deleted", "created"))
            or payload["after"] != os.environ["GITHUB_SHA"]):
        return {}
    commits = {row["id"] for row in payload["commits"]}
    if payload["after"] not in commits:
        return {}
    selected = {}
    for name, sha in live.items():
        if (name == default or not name.startswith(TEMPORARY) or sha not in commits
                or not re.fullmatch(r"[A-Za-z0-9._/-]+", name) or not re.fullmatch(r"[0-9a-f]{40}", sha)):
            continue
        # PR-backed branches have a separate, stricter close-event path.
        head = quote(repo.split("/")[0] + ":" + name, safe="")
        if api(f"repos/{repo}/pulls?state=all&head={head}&per_page=1") == []:
            selected[name] = sha
    return selected


def main():
    event, repo, default = (os.environ[key] for key in (
        "GITHUB_EVENT_NAME", "GITHUB_REPOSITORY", "DEFAULT_BRANCH"))
    if not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", repo) or not default:
        raise ValueError("Invalid repository or default branch")
    endpoint = f"repos/{repo}"
    if event == "pull_request_target":
        payload = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
        if payload["action"] != "closed" or payload["repository"]["full_name"] != repo:
            return
        closed = [payload["pull_request"]]
    elif event == "push":
        payload = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
        closed = []
    elif event in ("schedule", "workflow_dispatch"):
        # Limit the sweep to the latest page. A missing source branch is normal.
        closed = api(f"{endpoint}/pulls?state=closed&base={quote(default, safe='')}"
                     "&sort=updated&direction=desc&per_page=100")
    else:
        return

    live = {b["name"]: b["commit"]["sha"] for b in api(f"{endpoint}/branches?per_page=100", paged=True)
            if b["protected"] is False}
    selected = direct_merges(payload, repo, default, live) if event == "push" else {}
    for snapshot in closed:
        pair = candidate(snapshot, repo, default)
        if not pair or live.get(pair[0]) != pair[1]:
            continue
        current = api(f"{endpoint}/pulls/{int(snapshot['number'])}")
        if (current["number"] == snapshot["number"] and candidate(current, repo, default) == pair
                and disposable(current, endpoint)):
            selected[pair[0]] = pair[1]
    if not selected:
        return
    if api(endpoint)["default_branch"] != default:
        raise RuntimeError("Default branch changed")
    active = api(f"{endpoint}/pulls?state=open&per_page=100", paged=True)
    busy = {pr[side]["ref"] for pr in active for side in ("head", "base")}
    refs = {"refs/heads/" + name: sha for name, sha in selected.items() if name not in busy}
    if not refs:
        return
    # One compare-and-swap. A concurrent push to any selected head aborts the batch.
    subprocess.run(["git", "push", "--atomic",
                    *(f"--force-with-lease={ref}:{sha}" for ref, sha in refs.items()),
                    f"https://github.com/{repo}.git", *(":" + ref for ref in refs)],
                   check=True, timeout=90)


if __name__ == "__main__":
    main()
