"""Exercise the online worker and its public exports with a synthetic library record."""
from __future__ import annotations

import asyncio
import io
import json
import zipfile

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from research_source_review_fixture import with_source_review
from support.research_reviewer import install_catalog


@pytest.mark.parametrize("lang", ["en", "zh"])
def test_online_worker_exports_reviewed_chapters(tmp_path, monkeypatch, lang):
    install_catalog(monkeypatch, tmp_path, ("free-model", "reviewer"))
    from agent.harness import free_catalog
    from backend.web_v2 import report_api, research_jobs as jobs, research_report as report
    from mcp_tools.common import common_utils

    models = {name: report.model_option(name) for name in ("free-model", "reviewer")}
    routes, digest = free_catalog.free_routes()
    monkeypatch.setattr(report, "model_option", models.__getitem__)
    monkeypatch.setattr(jobs, "model_option", models.__getitem__)
    monkeypatch.setattr(free_catalog, "free_routes", lambda: (routes, digest))
    monkeypatch.setenv("WEBUI_V2_MODE", "online")
    monkeypatch.setenv("VENUS_ACCESS_DB", str(tmp_path / "access.db"))
    monkeypatch.setenv("VENUS_REPORT_ROOT", str(tmp_path / "reports"))
    monkeypatch.setenv("VENUS_WORKER_AUTOSTART", "0")
    monkeypatch.setattr(common_utils, "get_web_v2_root_dir", lambda: tmp_path / "web")
    queued, collected, writers, reviews = [], [], [], []
    active = maximum = 0

    def submit(command, *, owner, kind, resource, metadata, queue, **kwargs):
        assert resource == "research" and metadata["mode"] == "researcher"
        identity = queue.submit(owner, kind, resource, metadata=metadata)
        queued.append(identity)
        return identity, None

    async def collect(payload, update, **kwargs):
        collected.append(payload["lang"])
        data = {"protein": {"name": "Catalog index"}, "sources": [
            {"id": "S1", "title": "Library index", "url": "https://example.org/index",
             "kind": "literature", "evidence_level": "abstract",
             "text": "Records appeared in the library index in 2022."}],
            "steps": [], "sections": [], "partial": False, "report": ""}
        update(data)
        return data

    @with_source_review
    async def write(model, messages, tokens):
        nonlocal active, maximum
        active += 1
        maximum = max(maximum, active)
        writers.append((model, messages[0]["content"]))
        await asyncio.sleep(.002)
        active -= 1
        if lang == "zh":
            return ("## 馆藏记录\n" + "馆藏目录收录年份为二〇二二年" * 170 + "[S1]", False)
        return ("## Metadata\n" + "publication year index " * 180 + "[S1]", False)

    async def complete(model, messages, tokens, **kwargs):
        if kwargs.get("review_binding"):
            reviews.append(model)
        return await write(model, messages, tokens, **kwargs)

    monkeypatch.setattr(jobs, "launch", submit)
    monkeypatch.setattr(report, "run_research", collect)
    monkeypatch.setattr(report, "complete", complete)
    app = FastAPI()
    app.include_router(report_api.router)
    payload = dict(request_id="report-worker-001", model_id="free-model", reviewer_model_id="reviewer",
                   protein="Catalog index", accession="Q0ZZZ0", lang=lang,
                   focus="Publication dates only", analyses=["properties"])
    service = jobs.ResearchJobs()
    marker = "publication year index" if lang == "en" else "馆藏目录收录年份"
    with TestClient(app) as client, TestClient(app) as guest:
        submitted = client.post("/api/report/jobs", json=payload)
        assert submitted.status_code == 202, submitted.text[:120]
        job = submitted.json()
        assert job["status"] == "queued" and len(queued) == 1
        url = "/api/report/jobs/" + job["id"]
        assert guest.get(url).status_code == 404
        assert client.get(url + "/download").status_code == 409
        jobs.worker(job["id"])
        state = json.loads((service.folder(job["id"]) / "state.json").read_text())
        assert state["phase"] == "completed" and state["completed_chapters"] == 8
        assert collected == [lang] and 1 <= maximum <= 2
        assert len(writers) == 9 and len(set(writers[:8])) == 8
        assert set(reviews) == {"reviewer"} and {item[0] for item in writers} == {"free-model"}
        assert state["model_calls"] == len(writers) + len(reviews)
        assert all(c["status"] == "completed" for c in state["chapters"])
        service.queue.finish(queued[0], "completed")
        result = client.get(url).json()
        assert result["status"] == "completed" and result["completed_chapters"] == 8
        assert marker in result["report"]
        replay = client.post("/api/report/generate/stream", json=payload)
        assert replay.status_code == 200 and replay.text.count("event: done") == 1
        assert len(queued) == 1
        for fmt in ("md", "html", "json", "zip"):
            path = url + "/download?format=" + fmt
            assert guest.get(path).status_code == 404
            response = client.get(path)
            assert response.status_code == 200 and "no-store" in response.headers["cache-control"]
            if fmt == "zip":
                with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
                    assert archive.testzip() is None
                    assert any(name.endswith(".md") and marker.encode() in archive.read(name)
                               for name in archive.namelist())
            else:
                assert marker.encode() in response.content
