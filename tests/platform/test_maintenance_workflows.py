"""Publishing requires one successful sandbox run and an independent trusted job."""
from pathlib import Path

import yaml


WORKFLOWS = Path(__file__).resolve().parents[2] / ".github" / "workflows"


def workflow(name):
    # Preserve the "on" key and the exact Actions expressions.
    return yaml.load((WORKFLOWS / f"{name}.yml").read_text(), Loader=yaml.BaseLoader)


def test_every_candidate_has_its_own_native_gate():
    watch = workflow("harness-updates")
    jobs = watch["jobs"]
    assert "propose" not in jobs
    call = jobs["validate"]
    assert call["uses"] == "./.github/workflows/harness-candidate.yml"
    assert call["strategy"]["fail-fast"] == "false"
    for key in ("harness", "version", "pinned"):
        assert call["with"][key] == "${{ matrix." + key + " }}"
    assert call["with"]["propose"] == (
        "${{ github.event_name == 'schedule' || github.event_name == 'workflow_dispatch' }}"
    )
    assert "secrets" not in call
    candidate = workflow("harness-candidate")
    assert candidate["on"]["workflow_call"]["inputs"]["propose"]["default"] == "false"
    assert "propose" not in candidate["on"]["workflow_dispatch"]["inputs"]
    native = candidate["jobs"]["native"]
    assert native["permissions"] == {"contents": "read"}
    assert native["steps"][0]["with"]["persist-credentials"] == "false"
    assert "continue-on-error" not in native
    check, = [s for s in native["steps"] if "verify_candidate.py" in s.get("run", "")]
    assert "if" not in check and "continue-on-error" not in check
    assert "--live-model" not in check["run"]


def test_publish_job_uses_the_checked_pin_and_no_candidate_files():
    jobs = workflow("harness-candidate")["jobs"]
    publish = jobs["propose"]
    assert publish["needs"] == "native"
    assert "needs.native.result == 'success'" in publish["if"]
    assert "inputs.propose" in publish["if"]
    assert "github.event.repository.default_branch" in publish["if"]
    assert publish["permissions"] == {"contents": "write", "pull-requests": "write"}
    assert not any("download-artifact" in s.get("uses", "") for s in publish["steps"])
    step, = [s for s in publish["steps"] if "open_update_pr.py" in s.get("run", "")]
    for key in ("harness", "version", "pinned"):
        assert step["env"][key.upper()] == "${{ inputs." + key + " }}"


def test_cleanup_uses_only_the_trusted_default_branch():
    flow = workflow("branch-cleanup")
    assert flow["on"]["pull_request_target"] == {"types": ["closed"], "branches": ["main"]}
    assert {"schedule", "workflow_dispatch"} <= flow["on"].keys()
    job = flow["jobs"]["cleanup"]
    assert job["permissions"] == {"contents": "write", "pull-requests": "read"}
    assert "github.event.pull_request.head.repo.full_name == github.repository" in job["if"]
    assert "github.ref == format(" in job["if"]
    checkout, cleanup = job["steps"]
    assert checkout["uses"].startswith("actions/checkout@")
    assert checkout["with"] == {
        "ref": "${{ github.event.repository.default_branch }}",
        "persist-credentials": "false",
    }
    assert "${{" not in cleanup["run"]
    assert "python3 -I .github/scripts/cleanup_branches.py" in cleanup["run"]
