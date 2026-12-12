"""Dataset previews exercise the same policy and file readers as custom model jobs."""

import asyncio
import sys
import threading
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from backend.web_v2 import custom_model_api as api


class Split(list):
    def select(self, indices):
        return [self[index] for index in indices]


@pytest.mark.parametrize("predefined", [True, False])
def test_dataset_preview_loads_off_event_loop(monkeypatch, predefined):
    event_thread = threading.get_ident()
    requests = []

    def load_dataset(name):
        requests.append((name, threading.get_ident()))
        return {"train": Split([{"code": "x" * 122, "label": n} for n in range(5)])}

    def read_config(path):
        if path == api._CONSTANT_PATH:
            return {"dataset_configs": {"example": "example.json"}}
        return {"dataset": "test/example"}

    monkeypatch.setitem(sys.modules, "datasets", SimpleNamespace(load_dataset=load_dataset))
    monkeypatch.setattr(api, "_safe_read_json", read_config)
    monkeypatch.setattr(api, "is_online_mode", lambda: True)
    fields = {"dataset_selection": "Pre-defined", "dataset_config": "example"} if predefined else {
        "dataset_custom": "test/example"
    }
    result = asyncio.run(api.dataset_preview(api.DatasetPreviewRequest(**fields)))
    assert len(requests) == 1
    assert requests[0][0] == result["dataset_name"] == "test/example"
    assert requests[0][1] != event_thread
    assert result["stats"] == {"train": 5, "validation": 0, "test": 0}
    assert result["column_options"] == ["code", "label"]
    assert result["preview"]["rows"] == [
        {"code": "x" * 120 + "...", "label": str(n)} for n in range(3)
    ]


def test_online_preview_checks_dataset_id_before_loading(monkeypatch):
    monkeypatch.setattr(api, "_safe_read_json", lambda path: {})
    monkeypatch.setattr(api, "is_online_mode", lambda: True)
    monkeypatch.setattr(api, "preview_dataset", lambda name: pytest.fail("invalid ID reached loader"))
    with pytest.raises(HTTPException) as error:
        asyncio.run(api.dataset_preview(api.DatasetPreviewRequest(dataset_custom="../local")))
    assert error.value.status_code == 400
    assert "dataset ID" in error.value.detail


def test_uploaded_preview_uses_authorized_file_without_dataset_client(tmp_path, monkeypatch):
    source = tmp_path / "table.csv"
    source.write_text("code,label\nfirst,0\nsecond,1\n", encoding="utf-8")

    def resolve(name):
        assert name == "authorized.csv"
        return source

    monkeypatch.setattr(api, "_safe_read_json", lambda path: {})
    monkeypatch.setattr(api, "_resolve_client_file_path", resolve)
    monkeypatch.setitem(sys.modules, "datasets", None)
    result = asyncio.run(api.dataset_preview(api.DatasetPreviewRequest(test_file="authorized.csv")))
    assert result["stats"] == {"train": 0, "validation": 0, "test": 2}
    assert result["dataset_name"] == "authorized.csv"
    assert result["preview"]["rows"][0] == {"code": "first", "label": "0"}


@pytest.mark.parametrize("kind", ["training", "evaluation", "predict"])
@pytest.mark.parametrize("action", ["preview", "start"])
def test_custom_job_preparation_is_offloaded_with_request_scope(monkeypatch, kind, action):
    import httpx
    from fastapi import FastAPI
    from backend.web_v2.job_access import request_context

    monkeypatch.setenv("WEBUI_V2_MODE", "local")
    app = FastAPI()
    app.include_router(api.router)
    app.dependency_overrides[api._queue_owner] = lambda: "test-owner"
    path = f"/api/custom-model/{kind}/{action}"
    queued = []
    event_thread = threading.get_ident()

    def read_config(config_path):
        assert threading.get_ident() != event_thread
        assert config_path == api._CONSTANT_PATH
        return {"fixture": True}

    def normalize(fields, config):
        assert threading.get_ident() != event_thread
        assert request_context.get().url.path == path
        assert config == {"fixture": True}
        if fields.get("invalid"):
            raise HTTPException(400, "Invalid table")
        return {"validated": True}

    def enqueue(task, script, args, owner, response):
        queued.append((task, owner))
        return {"args": args}

    monkeypatch.setattr(api, "_safe_read_json", read_config)
    monkeypatch.setattr(api, "_normalize_" + kind + "_args", normalize)
    monkeypatch.setattr(api, "_queued_stream", enqueue)
    formatter = {"training": "preview_command", "evaluation": "preview_eval_command", "predict": "preview_predict_command"}
    monkeypatch.setattr(api, formatter[kind], lambda *args: "preview")

    async def exercise():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            rejected = await client.post(path, json={"args": {"invalid": True}})
            assert rejected.status_code == 400
            assert rejected.json()["detail"] == "Invalid table"
            assert not queued
            response = await client.post(path, json={"args": {}})
            assert response.status_code == 200
            assert response.json()["args"] == {"validated": True}
            assert request_context.get() is None

    asyncio.run(exercise())
    assert queued == ([(kind, "test-owner")] if action == "start" else [])
