"""Open a single reviewable Harness pin change from a trusted release-watch checkout."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

from check_releases import HARNESSES, eligible, replace_pin

MANIFEST = "configs/harness/versions.json"
BOT_EMAIL = "41898282+github-actions[bot]@users.noreply.github.com"


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def has_review(repo, branch):
    reviews = json.loads(run("gh", "pr", "list", "--repo", repo, "--head", branch,
                             "--state", "all", "--json", "isCrossRepository"))
    return any(not pr["isCrossRepository"] for pr in reviews)


def active_refs(repo):
    refs = run("gh", "api", "--paginate", f"repos/{repo}/pulls?state=open&per_page=100",
               "--jq", ".[] | .head.ref, .base.ref")
    return set(refs.splitlines())


def rollback_new_branch(repo, branch, created):
    # A lost response can still mean GitHub created the PR. Never remove a reused
    # branch or a commit another user pushed while the request was in flight.
    if not created or has_review(repo, branch) or branch in active_refs(repo):
        return
    tip = "refs/heads/" + branch
    run("git", "push", f"--force-with-lease={tip}:{created}", "origin", ":" + tip)


def propose(name, version, pinned):
    repo = os.environ["GITHUB_REPOSITORY"]
    base = os.environ["DEFAULT_BRANCH"]
    branch = f"automation/harness/{name}/{version}"
    if name not in HARNESSES or not eligible(name, version):
        raise ValueError("Invalid release candidate")
    tip = "refs/heads/" + branch
    run("git", "fetch", "--depth=1", "origin", "refs/heads/" + base)
    if run("git", "rev-parse", "FETCH_HEAD") != run("git", "rev-parse", "HEAD"):
        return "Default branch advanced during validation. Recheck the new revision."
    current = json.loads(run("git", "show", "FETCH_HEAD:" + MANIFEST))
    if current[name] != pinned:
        return "Pin already changed on the default branch"

    if has_review(repo, branch):
        return "A review already exists for this candidate"
    if any(ref.startswith(f"automation/harness/{name}/") for ref in active_refs(repo)):
        return "An earlier review for this harness remains open"

    created = None
    if run("git", "ls-remote", "--heads", "origin", tip):
        # Resume PR creation only if the branch still contains the original single-file proposal.
        run("git", "fetch", "--depth=2", "origin", tip)
        if (run("git", "show", "-s", "--format=%ae", "FETCH_HEAD") != BOT_EMAIL
                or run("git", "diff", "--name-only", "FETCH_HEAD^", "FETCH_HEAD") != MANIFEST):
            raise ValueError("Existing candidate branch requires manual review")
        before = json.loads(run("git", "show", "FETCH_HEAD^:" + MANIFEST))
        after = json.loads(run("git", "show", "FETCH_HEAD:" + MANIFEST))
        if before[name] != pinned or after != {**before, name: version}:
            raise ValueError("Existing candidate contents differ from this proposal")
    else:
        path = Path(MANIFEST)
        if json.loads(path.read_text())[name] != pinned:
            raise ValueError("Checkout does not match discovery")
        replace_pin(path, name, version)
        run("git", "add", "--", MANIFEST)
        run("git", "-c", "user.name=github-actions[bot]", "-c", f"user.email={BOT_EMAIL}",
            "commit", "--only", "-m", f"Propose {name} {version}", "--", MANIFEST)
        created = run("git", "rev-parse", "HEAD")
        # The empty expected SHA is a creation-only compare-and-swap.
        run("git", "push", f"--force-with-lease={tip}:", "origin", "HEAD:" + tip)

    try:
        workflow = f"{os.environ['GITHUB_SERVER_URL']}/{repo}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
        with tempfile.TemporaryDirectory() as directory:
            body = Path(directory) / "body.md"
            body.write_text(f"Updates the managed {name} pin from {pinned} to {version}.\n\n"
                            f"The [isolated native checks]({workflow}) passed for this version. "
                            "Review the changes and run any required live "
                            "checks before merging. Activation for new jobs is a separate operator action.\n")
            return run("gh", "pr", "create", "--repo", repo, "--base", base, "--head", branch,
                       "--draft", "--title", f"Update {name} to {version}", "--body-file", str(body))
    except (OSError, subprocess.CalledProcessError):
        rollback_new_branch(repo, branch, created)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("harness", choices=HARNESSES)
    parser.add_argument("version")
    parser.add_argument("pinned")
    args = parser.parse_args()
    print(propose(args.harness, args.version, args.pinned))
