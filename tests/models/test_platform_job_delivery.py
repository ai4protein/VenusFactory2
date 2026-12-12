"""Browser workspace and download contracts using an isolated numeric fixture."""
from io import BytesIO
from zipfile import ZipFile

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from backend.web_v2 import model_platform_api as api
from backend.web_v2.model_platform import Platform


@pytest.mark.parametrize("mode", ["online", "local"])
def test_private_numeric_submission_and_full_download(tmp_path, monkeypatch, mode):
    monkeypatch.setenv("WEBUI_V2_MODE", mode)
    service = Platform(tmp_path / "platform")
    monkeypatch.setattr(api, "service", service)
    app = FastAPI()
    app.include_router(api.router)
    prefix = "/api/model-platform"
    start = service.start
    monkeypatch.setattr(service, "model", lambda owner, name: {"name": "Test", "adapter": "fixture"})
    monkeypatch.setattr(service, "require_available", lambda card: card)
    monkeypatch.setattr(service, "start", lambda owner, kind, body: start(owner, kind, body, launch=False))

    with TestClient(app) as alice, TestClient(app) as bob:
        for client in (alice, bob):
            assert client.get(prefix + "/session").status_code == 200
        data = b"index,value\n" + b"".join(f"{i},{2*i}\n".encode() for i in range(45))
        upload = alice.post(prefix + "/datasets", files={"file": ("example.csv", data)})
        assert upload.status_code == 200, upload.text
        body = {"dataset_id": upload.json()["id"], "model_id": "test"}
        assert bob.post(prefix + "/predict", json=body).status_code == 404
        submit = alice.post(prefix + "/predict", json=body)
        assert submit.status_code == 200, submit.text
        job = submit.json()
        identity = job["id"]
        url = prefix + "/jobs/" + job["job_number"]
        assert job["status"] == "queued"
        assert alice.get(url + "/result").status_code == 409
        assert alice.get(url + "/artifacts").status_code == 409
        work = service.root / "work" / identity
        attachment = work / "files" / "summary.txt"
        attachment.parent.mkdir(parents=True)
        attachment.write_text("45 samples")

        def fixture(owner, name, dataset, config):
            assert alice.get(url).json()["status"] == "running"
            return {"rows": dataset["rows"], "artifacts": [str(attachment)]}

        monkeypatch.setattr(service, "predict", fixture)
        service.execute(identity)
        completed = alice.get(url).json()
        assert completed["status"] == "completed"
        detail = completed["result"]
        assert len(detail["preview"]) == 20 and detail["rows"] == 45
        history = prefix + "/job-history"
        assert alice.get(history).json()["active"] == 0
        assert bob.get(history).json()["items"] == []
        for suffix in ("", "/result", "/artifacts"):
            assert bob.get(url + suffix).status_code == 404
            assert bob.get(prefix + "/jobs/" + identity + suffix).status_code == 404
        archive = alice.get(detail["artifacts_download"])
        assert archive.status_code == 200
        assert "no-store" in archive.headers["cache-control"]
        with ZipFile(BytesIO(archive.content)) as bundle:
            assert bundle.namelist() == ["files/summary.txt"]
            assert bundle.read("files/summary.txt") == b"45 samples"
        output = alice.get(detail["download"])
        assert output.status_code == 200
        assert len(output.json()["rows"]) == 45
        assert "no-store" in output.headers["cache-control"]
        assert output.json()["artifacts"] == ["files/summary.txt"]
        assert str(work) not in output.text
        from backend.web_v2.model_platform import read, write
        stored = service.root / "results" / (identity + ".json")
        assert read(stored)["artifacts"] == [str(attachment)]
        write(stored, {"outputs": {"stage": {"artifacts": [str(attachment)]}}})
        nested = alice.get(url + "/result")
        assert nested.json()["outputs"]["stage"]["artifacts"] == ["files/summary.txt"]
        write(stored, {"artifacts": [str(tmp_path / "outside.txt")]})
        unavailable = alice.get(url + "/result")
        assert unavailable.status_code == 410
        assert str(tmp_path) not in unavailable.text
        write(stored, {"artifacts": ["files/summary.txt"], "outputs": None})
        assert alice.get(url + "/result").json()["artifacts"] == ["files/summary.txt"]
        assert alice.get(url + "/artifacts").status_code == 200
        for malformed in (None, [], {"outputs": []}, {"outputs": {"stage": None}},
                          {"artifacts": [{"path": str(attachment)}]}, {"artifacts": "bad"}):
            write(stored, malformed)
            for suffix in ("/result", "/artifacts"):
                response = alice.get(url + suffix)
                assert response.status_code == 410
                assert str(tmp_path) not in response.text
        stored.unlink()
        assert alice.get(url + "/result").status_code == 410
        assert alice.get(url + "/artifacts").status_code == 410
