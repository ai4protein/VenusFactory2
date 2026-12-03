"""API and archive acceptance must describe the current reviewed documents."""
import asyncio
import copy
import hashlib
import json
import zipfile
from unittest.mock import patch

import pytest

from backend.web_v2 import research_longform as lf
from backend.web_v2 import research_report as research
from backend.web_v2.job_queue import JobQueue
from backend.web_v2.research_dossier import build_dossier
from backend.web_v2.research_jobs import ResearchJobs, write
from support.research_reviewer import reviewer_catalog as _reviewer_catalog  # noqa: F401
from research_source_review_fixture import with_source_review

PROSE = "The reference records the measured observation under the stated assay conditions. " * 40 + "[S1]"


@pytest.fixture
def accepted():
    async def collect(*args, **kwargs):
        return {"protein": {"name": "Fixture protein"}, "steps": [], "sections": [],
                "sources": [{"id": "S1", "title": "Fixture", "url": "https://example.org/reference",
                             "kind": "database", "evidence_level": "annotation", "text": PROSE}]}

    @with_source_review
    async def complete(*args):
        return PROSE, False

    with patch.object(research, "run_research", side_effect=collect), patch.object(research, "complete", side_effect=complete):
        value = asyncio.run(lf.run_long_report(
            {"model_id": "fixture", "analyses": ["properties"], "lang": "en"}, lambda state: None))
    assert value["completed_chapters"] == 8 and not value["partial"]
    return {**value, "status": "completed", "id": "a" * 32}


def owner_job(tmp_path, state, lang="en"):
    queue = JobQueue(tmp_path / "queue")
    jobs = ResearchJobs(tmp_path / "reports", queue)
    identity = state["id"]
    qid = queue.submit("alice", "protein-research", "research")
    queue.finish(qid, "completed")
    jobs.records.register("report", identity, "alice", "research", "Fixture protein", 1)
    write(jobs.folder(identity) / "request.json", {
        "id": identity, "owner": "alice", "created": 1, "title": "Fixture protein",
        "queue_id": qid, "payload": {"model_id": "fixture", "analyses": ["properties"], "lang": lang}})
    write(jobs.folder(identity) / "state.json", state)
    return jobs, identity


def invalidate_chapters(state, count):
    for chapter in state["chapters"][:count]:
        chapter["draft"] += " NEW_UNREVIEWED_CLAIM [S1]"
    return state


@pytest.mark.parametrize("changed", [1, 4])
def test_owner_counts_only_currently_reviewed_chapters(tmp_path, accepted, changed):
    state = invalidate_chapters(accepted, changed)
    jobs, identity = owner_job(tmp_path, state)
    path = jobs.folder(identity) / "state.json"
    before = path.read_bytes()

    result = jobs.get("alice", identity, include_evidence=True)

    assert result["completed_chapters"] == 8 - changed
    assert result["minimum_met"] is (8 - changed >= 5)
    assert result["partial"] and result["status"] == "incomplete"
    assert result["phase"] == "incomplete"
    assert result["resumable"] and result["model_calls"] == state["model_calls"]
    assert result["review_status"] == "partial"
    assert "NEW_UNREVIEWED_CLAIM" not in result["report"]
    assert result["chapters"][0]["draft"] == state["chapters"][0]["draft"]
    assert result["source_review"] == state["source_review"]
    assert path.read_bytes() == before
    with pytest.raises(FileNotFoundError):
        jobs.get("bob", identity)


def test_archive_reconciles_counts_and_keeps_original_drafts(accepted):
    state = invalidate_chapters(accepted, 4)
    original = copy.deepcopy(state)
    with build_dossier(state) as handle, zipfile.ZipFile(handle) as bundle:
        overview = json.loads(bundle.read("overview.json"))
        assert overview["completed_chapters"] == 4 and not overview["minimum_met"]
        assert overview["partial"] and overview["status"] == "incomplete"
        assert b"NEW_UNREVIEWED_CLAIM" not in bundle.read("report.md")
        assert bundle.read("drafts/01.md").decode() == state["chapters"][0]["draft"]
        assert bundle.read("drafts/editor.md").decode() == state["review"]
        assert json.loads(bundle.read("chapters/index.json"))[0]["status"] == "partial"
        manifest = json.loads(bundle.read("manifest.json"))
        assert manifest["partial"]
        for row in manifest["files"]:
            assert hashlib.sha256(bundle.read(row["path"])).hexdigest() == row["sha256"]
    assert state == original


@pytest.mark.parametrize("queue_status", ["queued", "running", "cancelled", "interrupted"])
def test_review_counters_do_not_override_queue_lifecycle(tmp_path, monkeypatch, accepted, queue_status):
    state = invalidate_chapters(accepted, 4)
    jobs, identity = owner_job(tmp_path, state)
    monkeypatch.setattr(jobs.queue, "public", lambda *args: {"status": queue_status, "message": ""})
    result = jobs.get("alice", identity)
    assert result["status"] == queue_status
    assert result["completed_chapters"] == 4 and not result["minimum_met"]
    assert result["resumable"] is (queue_status == "interrupted")


def test_report_level_review_policy_also_applies_to_legacy_chapter_rows(tmp_path, accepted):
    for chapter in accepted["chapters"]:
        chapter.pop("evidence_review_required")
        chapter.pop("source_review")
    jobs, identity = owner_job(tmp_path, accepted)
    result = jobs.get("alice", identity)
    assert result["completed_chapters"] == 0 and not result["minimum_met"]
    assert result["status"] == "incomplete"
    assert PROSE not in result["report"]


@pytest.mark.parametrize(("lang", "notice"), [
    ("en", "> **Incomplete report** · 4 chapters passed review. At least 5 are required."),
    ("zh", "> **报告未完成** · 已通过审核 4 章，最低要求 5 章。"),
])
def test_stale_report_downloads_show_current_acceptance_after_title(tmp_path, monkeypatch, accepted, lang, notice):
    from backend.web_v2 import report_api

    jobs, identity = owner_job(tmp_path, invalidate_chapters(accepted, 4), lang)
    checkpoint = jobs.folder(identity) / "state.json"
    original = checkpoint.read_bytes()
    report = jobs.get("alice", identity, include_evidence=True)
    monkeypatch.setattr(report_api, "ResearchJobs", lambda: jobs)
    markdown = asyncio.run(report_api.download(identity, "md", "alice")).body.decode()
    assert notice not in report["report"]
    assert markdown.splitlines()[:3] == ["# Fixture protein", "", notice]
    assert "NEW_UNREVIEWED_CLAIM" not in markdown
    with build_dossier(report, {"lang": lang}) as handle, zipfile.ZipFile(handle) as archive:
        assert archive.read("report.md") == markdown.encode()
        assert markdown.count(notice) == 1
        assert b"NEW_UNREVIEWED_CLAIM" in archive.read("drafts/01.md")
    assert checkpoint.read_bytes() == original


def test_unstructured_partial_report_keeps_its_body_without_an_invented_count():
    from backend.web_v2.research_documents import report_status_markdown

    body = "# Legacy report\n\nOriginal observations."
    state = {"status": "interrupted", "partial": True}
    marked = report_status_markdown(body, state, "en")
    assert marked == "# Legacy report\n\n> **Interrupted report**\n\nOriginal observations."
    assert report_status_markdown(marked, state, "en") == marked


def test_accepted_report_has_identical_api_and_archive_completion(tmp_path, accepted):
    original = copy.deepcopy(accepted)
    jobs, identity = owner_job(tmp_path, accepted)
    result = jobs.get("alice", identity, include_evidence=True)
    assert result["status"] == "completed" and not result["partial"]
    assert result["report"].splitlines()[:3] == ["# Fixture protein", "", "## Contents"]
    assert result["completed_chapters"] == 8 and result["minimum_met"]
    assert not result["resumable"]
    with build_dossier(result) as handle, zipfile.ZipFile(handle) as bundle:
        overview = json.loads(bundle.read("overview.json"))
        assert overview["status"] == "completed" and not overview["partial"]
        assert overview["completed_chapters"] == 8 and overview["minimum_met"]
        assert bundle.read("report.md").decode() == result["report"]
    assert accepted == original


def test_rechecked_report_still_cannot_exceed_resume_or_model_budget(tmp_path, accepted):
    state = invalidate_chapters(accepted, 4)
    state["model_calls"] = state["model_call_limit"]
    jobs, identity = owner_job(tmp_path, state)
    result = jobs.get("alice", identity)
    assert result["status"] == "incomplete" and not result["resumable"]
    assert result["completed_chapters"] == 4
    with pytest.raises(ValueError, match="budget"):
        jobs.resume("alice", identity)


@pytest.mark.parametrize("saved_policy", [None, False])
def test_legacy_specialist_report_requires_review_without_modifying_checkpoint(
    tmp_path, accepted, saved_policy
):
    state = accepted
    if saved_policy is None:
        state.pop("evidence_review_required")
    else:
        state["evidence_review_required"] = saved_policy
    state.pop("source_review")
    state.pop("review_source_review")
    for chapter in state["chapters"]:
        chapter.pop("evidence_review_required")
        chapter.pop("source_review")
    original = copy.deepcopy(state)
    jobs, identity = owner_job(tmp_path, state)
    checkpoint = jobs.folder(identity) / "state.json"
    saved = checkpoint.read_bytes()

    result = jobs.get("alice", identity, include_evidence=True)

    assert result["completed_chapters"] == 0
    assert not result["minimum_met"]
    assert result["status"] == result["phase"] == "incomplete"
    assert result["review_status"] == "partial"
    assert result["model_calls"] == original["model_calls"]
    assert PROSE not in result["report"]
    assert checkpoint.read_bytes() == saved
    with build_dossier(state) as handle, zipfile.ZipFile(handle) as bundle:
        overview = json.loads(bundle.read("overview.json"))
        assert overview["completed_chapters"] == 0
        assert overview["status"] == "incomplete"
        assert overview["model_calls"] == original["model_calls"]
        assert PROSE not in bundle.read("report.md").decode()
        assert bundle.read("drafts/01.md").decode() == original["chapters"][0]["draft"]
        assert bundle.read("drafts/editor.md").decode() == original["review"]
    assert state == original


@pytest.mark.parametrize("queue_status", ["failed", "interrupted", "cancelled", "completed", "incomplete", "paused", "waiting_for_input", "running", "queued"])
def test_terminal_job_view_does_not_report_a_live_source_review_or_rewrite_its_audit(
    tmp_path, monkeypatch, accepted, queue_status
):
    accepted["source_review"].update(status="checking", pending=1)
    accepted["source_review"]["attempts"].append({"status": "running", "request": {"units": []}})
    original = copy.deepcopy(accepted)
    jobs, identity = owner_job(tmp_path, accepted)
    checkpoint = jobs.folder(identity) / "state.json"
    saved = checkpoint.read_bytes()
    monkeypatch.setattr(jobs.queue, "public", lambda *args: {"status": queue_status, "message": ""})

    view = jobs.get("alice", identity)
    expected = "checking" if queue_status in {"running", "queued"} else "interrupted"
    assert view["source_review_summary"]["status"] == expected
    assert view["source_review_summary"]["pending"] == 1
    assert view["model_calls"] == original["model_calls"]
    audit = jobs.get("alice", identity, include_evidence=True)
    assert audit["source_review"] == original["source_review"]
    assert checkpoint.read_bytes() == saved


def test_legacy_report_summary_recovers_outstanding_units_without_rewriting_audit(tmp_path, accepted):
    review = accepted["source_review"]
    first, second = list(review["documents"].values())[:2]
    first.update(units=5, assessed=2, passed=1, status="partial")
    second.update(units=4, assessed=2, passed=2, status="partial")
    review.update(pending=2, status="partial")
    jobs, identity = owner_job(tmp_path, accepted)
    checkpoint = jobs.folder(identity) / "state.json"
    original = checkpoint.read_bytes()
    assert jobs.get("alice", identity)["source_review_summary"]["pending"] == 5
    assert jobs.get("alice", identity, include_evidence=True)["source_review"]["pending"] == 2
    assert checkpoint.read_bytes() == original
