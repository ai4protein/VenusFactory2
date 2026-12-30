"""Synthetic report transport, real owner cookies, job storage, queue and downloads."""
from __future__ import annotations

import io
import json
import zipfile

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient


@pytest.mark.parametrize("lang", ["en", "zh"])
def test_online_report_retry_download_and_session_ownership(tmp_path, monkeypatch, lang):
    for key, folder in {
        "VENUS_ACCESS_DB": "access.db", "VENUS_RUNTIME_ROOT": "runtime", "VENUS_REPORT_ROOT": "reports",
        "VENUS_JOB_QUEUE_ROOT": "queue", "VENUS_USAGE_DB": "usage.db",
    }.items():
        monkeypatch.setenv(key, str(tmp_path / folder))
    monkeypatch.setenv("WEBUI_V2_MODE", "online")
    monkeypatch.setenv("VENUS_WORKER_AUTOSTART", "0")
    from backend.web_v2 import report_api, research_jobs as jobs, research_review_binding
    from mcp_tools.common import common_utils

    # Keep the HTTP and storage paths intact. This fixture has no account or model.
    monkeypatch.setattr(common_utils, "get_web_v2_root_dir", lambda: tmp_path / "web")
    monkeypatch.setattr(jobs, "model_option", lambda _: None)
    monkeypatch.setattr(research_review_binding, "bind_payload", lambda value, **kwargs: dict(value))
    launched = []

    def submit(command, *, owner, kind, resource, metadata, queue, **kwargs):
        assert resource == "research" and metadata["mode"] == "researcher"
        identity = queue.submit(owner, kind, resource, metadata=metadata)
        launched.append(identity)
        return identity, None

    monkeypatch.setattr(jobs, "launch", submit)
    app = FastAPI()
    app.include_router(report_api.router)
    base = "/api/report"
    payload = dict(request_id="report-test-001", model_id="offline", protein="Catalog test",
                   accession="Q0ZZZ0", lang=lang, focus="Publication dates only", analyses=["literature"])
    service = jobs.ResearchJobs()
    with TestClient(app) as client, TestClient(app) as other:
        assert client.get(base + "/jobs").json() == {"items": []}
        assert client.post(base + "/jobs", json={**payload, "analyses": []}).status_code == 422
        assert client.post(base + "/jobs", json={**payload, "accession": ""}).status_code == 422
        assert not launched
        data = b"title,year\nLibrary index,2022\n"
        upload = client.post(base + "/materials", files={"file": ("index.csv", data, "text/csv")})
        assert upload.status_code == 200
        material_id = upload.json()["id"]
        payload["material_ids"] = [material_id]
        created = client.post(base + "/jobs", json=payload)
        assert created.status_code == 202
        job = created.json()
        assert job["status"] == "queued" and len(launched) == 1
        url = base + "/jobs/" + job["id"]
        folder = service.folder(job["id"])
        repeat = client.post(base + "/generate", json=payload)
        assert repeat.json()["id"] == job["id"] and len(launched) == 1
        assert client.post(base + "/jobs", json={**payload, "focus": "Changed"}).status_code == 422
        assert client.delete(url).status_code == 422
        assert client.get(url + "/download").status_code == 409
        assert client.get(url + "/materials/" + material_id).content == data
        assert other.get(base + "/jobs").json()["items"] == []
        for suffix in ["", "/materials/" + material_id, "/download?format=zip"]:
            assert other.get(url + suffix).status_code == 404
        assert other.post(url + "/resume").status_code == 404

        jobs.write(folder / "state.json", {"status": "failed", "stop_reason": "timeout", "model_calls": 1})
        previous = (folder / "state.json").read_bytes()
        service.queue.finish(launched[-1], "failed", "time limit")
        failed = client.get(url).json()
        assert failed["resumable"] and failed["status"] == "failed"
        retry = client.post(url + "/resume", json={})
        assert retry.status_code == 202 and len(launched) == 2
        assert retry.json()["job_number"] == job["job_number"]
        snapshots = list((folder / "attempts").glob("*.json"))
        assert len(snapshots) == 1 and snapshots[0].read_bytes() == previous

        jobs.write(folder / "state.json", {"status": "completed", "report": "# Library index\nYear 2022",
                                         "tool_receipts": {"fixture": "internal-only"}, "model_calls": 2})
        service.queue.finish(launched[-1], "completed")
        result = client.get(url).json()
        assert result["status"] == "completed" and "tool_receipts" not in result
        assert len(client.get(base + "/jobs").json()["items"]) == 1
        replay = client.post(base + "/generate/stream", json=payload)
        assert replay.status_code == 200 and len(launched) == 2
        assert replay.headers["content-type"].startswith("text/event-stream")
        assert replay.text.count("event: done") == 1 and "internal-only" not in replay.text
        terminal = json.loads(replay.text.split("event: done\ndata: ")[1])
        assert terminal["id"] == job["id"] and terminal["status"] == "completed"
        for fmt in ("md", "html", "json", "zip"):
            response = client.get(url + "/download", params={"format": fmt})
            assert response.status_code == 200 and "no-store" in response.headers["cache-control"]
            assert b"internal-only" not in response.content
            if fmt == "zip":
                with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
                    assert archive.testzip() is None
                    assert any(name.endswith(".md") and b"Library index" in archive.read(name)
                               for name in archive.namelist())
            else:
                assert b"Library index" in response.content
        assert other.get(url + "/download?format=json").status_code == 404
        assert client.delete(url).status_code == 200
        assert client.get(url).status_code == 404 and client.get(base + "/jobs").json()["items"] == []
        assert (folder / "state.json").is_file() and snapshots[0].read_bytes() == previous

        followup = client.post(base + "/jobs", json={**payload, "request_id": "report-test-002"})
        assert followup.status_code == 202 and len(launched) == 3
        cancel = base + "/jobs/" + followup.json()["id"] + "/cancel"
        assert other.post(cancel).status_code == 404
        assert client.post(cancel).json()["status"] == "cancelled"
