import copy
import hashlib
import io
import json
import re
import zipfile

import pytest

from backend.web_v2.research_dossier import archive_chunks, build_dossier


def report():
    return {
        "id": "a"*32, "title": "Protein study", "job_number": "VF-TEST",
        "status": "completed", "partial": True, "report": "# Protein\nEvidence [S1].",
        "chapters": [{"id": "../bad", "title": "Identity", "status": "partial",
                      "draft": "Measured evidence [S1].", "source_ids": ["S1"]}],
        "sources": [{"id": "../../secret", "title": "../.env", "kind": "user_material",
                     "url": "/api/report/materials/owned", "text": "[Row 1] 3.2",
                     "extraction": {"truncated": True}, "local_path": "/private/secret"}],
        "sections": [{"id": "properties", "title": "Properties", "data": {"length": 4}}],
        "remote_services": [{"id": "blast", "status": "completed", "count": 1,
                             "query": "MKWA", "hits": [{"accession": "P00001"}]}],
        "owner": "private-owner", "queue": {"log_path": "/private/secret"},
        "session_access_token": "not-exported",
    }


def test_dossier_preserves_evidence_and_hashes_without_using_source_filenames():
    handle = build_dossier(report(), {"sequence": "MKWA", "api_key": "not-exported"})
    with handle, zipfile.ZipFile(handle) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names))
        assert all(not n.startswith("/") and ".." not in n.split("/") for n in names)
        assert "materials/001.txt" in names and "inputs/protein.fasta" in names
        assert json.loads(archive.read("overview.json"))["partial"] is True
        assert archive.read("materials/001.txt") == b"[Row 1] 3.2"
        assert "Original attachments" in archive.read("README.md").decode()
        contents = b"".join(archive.read(n) for n in names)
        assert b"not-exported" not in contents and b"/private/secret" not in contents
        assert b"private-owner" not in contents
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["partial"] and manifest["report_id"] == "a"*32
        assert {row["path"] for row in manifest["files"]} == set(names) - {"manifest.json"}
        for row in manifest["files"]:
            raw = archive.read(row["path"])
            assert len(raw) == row["bytes"]
            assert hashlib.sha256(raw).hexdigest() == row["sha256"]
        assert json.loads(archive.read("chapters/index.json"))[0]["status"] == "partial"


def test_package_limit_and_missing_report_are_rejected(monkeypatch):
    import backend.web_v2.research_dossier as module
    with pytest.raises(ValueError, match="ready"):
        build_dossier({})
    monkeypatch.setattr(module, "MAX_TOTAL_BYTES", 30)
    with pytest.raises(ValueError, match="size limit"):
        build_dossier(report())


def test_stream_closes_spooled_file_on_complete_and_on_early_close():
    for early in [False, True]:
        handle = build_dossier(report())
        chunks = archive_chunks(handle)
        if early:
            next(chunks)
            chunks.close()
        else:
            assert b"".join(chunks).startswith(b"PK")
        assert handle.closed

@pytest.mark.parametrize("saved_input", [False, True])
def test_download_zip_is_owner_scoped_and_private(tmp_path, monkeypatch, saved_input):
    from fastapi import FastAPI, Request
    from fastapi.testclient import TestClient

    from backend.web_v2 import report_api as api
    from backend.web_v2.job_queue import JobQueue
    from backend.web_v2.research_jobs import ResearchJobs, write
    queue = JobQueue(tmp_path / "queue")
    jobs = ResearchJobs(tmp_path / "reports", queue)
    identity = "b" * 32
    qid = queue.submit("alice", "protein-research", "research")
    queue.finish(qid, "completed")
    jobs.records.register("report", identity, "alice", "research", "Example", 1)
    write(jobs.folder(identity) / "request.json", {
        "id": identity, "owner": "alice", "title": "Example", "created": 1, "queue_id": qid,
        "payload": {"model_id": "fixture", "analyses": ["properties"], "sequence": "MKWA"}})
    state = {"report": "# Example", "sources": [],
             "source_review": {"policy": "source_review.v1", "status": "partial", "units": {},
                               "attempts": [{"response": "PRIVATE_REVIEW_RESPONSE"}]}}

    if saved_input:
        from backend.web_v2.research_input_snapshot import save_inputs
        ref = save_inputs(jobs.folder(identity) / "input_snapshots", {
            "sequence": "ACDE", "structure_pdb": "", "origin": "uniprot",
            "entry": {"primaryAccession": "P00918"}, "protein": {"name": "Reference"}})
        state["input_snapshot"] = ref
    write(jobs.folder(identity) / "state.json", state)
    monkeypatch.setattr(api, "ResearchJobs", lambda: jobs)
    app = FastAPI()
    app.include_router(api.router)
    def test_owner(request: Request): return request.headers.get("x-test-owner", "bob")
    app.dependency_overrides[api.owner] = test_owner
    with TestClient(app) as client:
        path = "/api/report/jobs/" + identity + "/download?format=zip"
        assert client.get(path).status_code == 404
        response = client.get(path, headers={"x-test-owner": "alice"})
        detail = client.get("/api/report/jobs/" + identity, headers={"x-test-owner": "alice"})
        assert detail.status_code == 200 and "PRIVATE_REVIEW_RESPONSE" not in detail.text
        assert detail.json()["source_review_summary"]["policy"] == "source_review.v1"
        assert "source_review" in json.loads((jobs.folder(identity) / "state.json").read_text())

        if saved_input:
            snapshot = jobs.folder(identity) / "input_snapshots" / (ref["sha256"] + ".json")
            snapshot.write_bytes(b"changed")
            assert client.get(path, headers={"x-test-owner": "alice"}).status_code == 422
            assert client.get(path).status_code == 404
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/zip"
    assert response.headers["cache-control"] == "private, no-store"
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert b"PRIVATE_REVIEW_RESPONSE" in archive.read("verification/source-review.json")
        assert archive.read("inputs/protein.fasta") == (b">query\nACDE\n" if saved_input else b">query\nMKWA\n")


def test_dossier_retains_collection_outcomes_without_internal_state():
    state = report()
    state["steps"] = [
        {"id": "identity", "status": "completed", "message": "Reference protein"},
        {"id": "ensembl", "status": "unavailable", "message": "Source temporarily unavailable",
         "owner": "private-owner", "log_path": "/private/secret", "api_key": "not-exported"},
        {"id": "opentargets_drugs", "status": "empty", "message": "0"},
        {"id": "opentargets_diseases", "status": "completed", "message": "1"},
    ]
    original = copy.deepcopy(state)
    handle = build_dossier(state)
    with handle, zipfile.ZipFile(handle) as archive:
        overview = json.loads(archive.read("overview.json"))
        assert overview["steps"] == [
            {"id": "identity", "status": "completed", "message": "Reference protein"},
            {"id": "ensembl", "status": "unavailable", "message": "Source temporarily unavailable"},
            {"id": "opentargets_drugs", "status": "empty", "message": "0"},
            {"id": "opentargets_diseases", "status": "completed", "message": "1"},
        ]
        assert overview["partial"] is True
        contents = b"".join(archive.read(n) for n in archive.namelist())
        for private in (b"private-owner", b"/private/secret", b"not-exported"):
            assert private not in contents
    assert state == original


def test_legacy_dossier_does_not_infer_unrecorded_collection_outcomes():
    handle = build_dossier(report())
    with handle, zipfile.ZipFile(handle) as archive:
        assert json.loads(archive.read("overview.json"))["steps"] == []


@pytest.mark.parametrize("lang", ["zh", "en"])
def test_guide_links_only_packaged_files_and_separates_empty_from_unfinished(lang):
    state = report()
    state["status"] = "interrupted"
    state["chapters"] += [
        {"id": "ok", "title": "Data & methods", "draft": "Results", "status": "completed"},
        {"id": "no", "title": "Bad](https://bad.invalid)\n## Injected", "status": "writing"},
    ]
    state["steps"] = [{"status": s} for s in ("empty", "completed", "unavailable", "pending")]
    state["review"] = "PRIVATE_DRAFT"
    state["source_review"] = {"status": "partial", "units": {}, "attempts": [{"response": "PRIVATE_REVIEW"}]}
    state["predictions"] = [{"id": "missing"}, {"id": "with-csv"}]
    raw = b"x,y\n1,2\n"
    artifact = {"id": "with-csv", "status": "included", "content": raw, "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(), "validation": "worker_sha256"}
    original = copy.deepcopy(state)
    with build_dossier(state, {"lang": lang}, [artifact]) as handle, zipfile.ZipFile(handle) as bundle:
        guide = bundle.read("README.md").decode()
        links = re.findall(r"\]\(([^)]+)\)", guide)
        assert set(links) <= set(bundle.namelist())
        assert {"report.md", "overview.json", "manifest.json", "chapters/index.json", "chapters/02.md",
                "drafts/01.md", "drafts/editor.md", "verification/claims.json", "verification/source-review.json",
                "references.json", "sources/001.json", "materials/001.txt", "services/001.json",
                "analyses/001.json", "predictions/index.json", "predictions/002.csv"} <= set(links)
        assert "1/3" in guide and "1/2" in guide and "Data & methods" in guide
        assert not any(s in guide for s in ("PRIVATE", "Injected", "https:", ".env", "../", "inputs/"))
        if lang == "zh":
            assert "报告已中断" in guide and "1 项无结果 · 2 项未完成" in guide
            assert "[Data & methods](chapters/02.md) · 已收录" in guide
        else:
            assert "Interrupted report" in guide and "1 empty · 2 unfinished" in guide
            assert "[Data & methods](chapters/02.md) · Included" in guide
    assert state == original


def test_guide_delegates_acceptance_to_current_report_view_and_preserves_legacy_limits():
    state = report()
    state.update(evidence_review_required=True, completed_chapters=8, partial=False)
    state["chapters"][0]["status"] = "completed"
    with build_dossier(state) as handle, zipfile.ZipFile(handle) as bundle:
        guide = bundle.read("README.md").decode()
        assert "Incomplete report" in guide and "0/1" in guide and "At least 5" in guide
        assert "No source review was recorded" in guide
        assert "chapters/01.md) · Incomplete" in guide and "drafts/01.md" in guide
        assert "verification/" not in guide and "predictions/" not in guide
    with build_dossier({"report": "# Title", "status": "completed"}) as handle, zipfile.ZipFile(handle) as bundle:
        guide = bundle.read("README.md").decode()
        assert "Report complete" in guide
        assert "chapters/" not in guide and "Recorded steps" not in guide
        assert all(path in bundle.namelist() for path in re.findall(r"\]\(([^)]+)\)", guide))


def test_guide_bounds_large_source_lists_and_retains_revision_links():
    state = report()
    state["sources"].extend({"id": f"S{n}", "kind": "reference"} for n in range(2, 102))
    state["chapters"][0]["draft_history"] = [{"draft": "PRIVATE_CHAPTER_VERSION"}]
    state["review"] = "PRIVATE_REVIEW"
    state["review_attempts"] = [{"draft": "PRIVATE_REVIEW_VERSION"}]
    state["source_review_history"] = [{"status": "partial"}]
    state["review_source_review_history"] = [{"status": "partial"}]
    state["collection_partial"] = True
    with build_dossier(state) as handle, zipfile.ZipFile(handle) as bundle:
        guide = bundle.read("README.md").decode()
        assert "Sources with truncated text · 1" in guide and "Evidence collection is incomplete" in guide
        assert "Source snapshots (101)" in guide and "All files](manifest.json)" in guide
        assert guide.count("](sources/") == 5 and "sources/101.json" in bundle.namelist()
        assert "PRIVATE" not in guide
        links = set(re.findall(r"\]\(([^)]+)\)", guide))
        assert {"drafts/chapters/01/index.json", "drafts/editor/index.json",
                "verification/previous-reviews.json", "verification/previous-editor-reviews.json"} <= links
        assert links <= set(bundle.namelist())
