"""A diagnostic rechecks a historical step without advancing the notebook."""
from copy import deepcopy
import json

import pytest

from agent.scientist.evidence_lab import engine
from agent.scientist.evidence_lab import feedback as fb
from agent.scientist.evidence_lab import notebook as nb

RUN = "a" * 32


def persist(folder, record):
    path = folder / RUN / "run.json"
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(record), encoding="utf-8")
    return path


@pytest.fixture()
def history(tmp_path):
    rows, source = engine.load("review_indexing")
    timeline = []
    for i, probe in enumerate(("words+field", "question+field", "colon+field")):
        program = dict(engine.FOUNDER, partitions=["field", "words", "colon", probe], prior=15 + i)
        step, _ = engine.evaluate(rows, timeline, program)
        timeline.append(step)
    record = dict(id=RUN, created_at="2026-01-01T00:00:00Z", topic="review_indexing",
                  route="desktop", snapshot=source["sha256"], step="scientist", status="complete",
                  history=timeline, decision=step["decision"], answer={"program": step["proposed"]})
    persist(tmp_path, record)
    return record


def test_on_demand_only_uses_actual_parent_and_original_years(tmp_path, history, monkeypatch):
    original = (tmp_path / RUN / "run.json").read_bytes()
    calls = []
    measure = fb.measure
    actual = history["history"]
    prior = actual[:-1]

    def observe(rows, year, parent, proposed):
        calls.append(year)
        assert max(row.year for row in rows) == year < engine.FINAL_YEAR
        assert parent == prior[-1]["active"] and proposed == actual[-1]["proposed"]
        return measure(rows, year, parent, proposed)

    monkeypatch.setattr(fb, "measure", observe)
    monkeypatch.setattr(nb.desktop, "request", lambda *a, **k: pytest.fail("unexpected model call"))
    monkeypatch.setattr(nb, "_store", lambda *a, **k: pytest.fail("unexpected notebook write"))
    assert nb.list_runs(tmp_path)[0]["generation"] == 3
    assert not calls
    result = nb.diagnostic(tmp_path, RUN)
    assert calls == [2023, 2024]
    assert result["recorded"] == history["decision"]
    for key in ("misses", "positive_gates", "gate_z", "audit_z"):
        assert result[key] == fb.margins(prior)[key]
    assert set(result) == {"run_id", "recorded", "action", "reason", "gate_year", "audit_year",
                           "misses", "positive_gates", "gate_z", "audit_z"}
    assert (tmp_path / RUN / "run.json").read_bytes() == original


@pytest.mark.parametrize("gate,audit,worst,recorded,action,reason", [
    (0, .1, .1, "reject", "reject", "gate_no_gain"),
    (.5, -.1, -.1, "reverse", "rollback", "audit_no_gain"),
    (.5, .2, 0, "accept", "rollback", "journal_sensitive"),
    (.5, .1, .01, "accept", "rollback", "audit_uncertain"),
    (.5, .2, .1, "accept", "accept", "replicated"),
])
def test_retrospective_rule_and_reason(tmp_path, history, monkeypatch, gate, audit, worst,
                                      recorded, action, reason):
    step = deepcopy(history["history"][0])
    step["gate"].update(gain=gate, se=.1)
    step["audit"].update(gain=audit, se=.1)
    step.update(decision=recorded, active=step["proposed"] if recorded == "accept" else step["parent"])
    history.update(history=[step], decision=recorded, answer={"program": step["proposed"]})
    persist(tmp_path, history)

    def measure(rows, year, parent, proposed):
        return dict(step["gate" if year == 2019 else "audit"], worst_drop=worst)

    monkeypatch.setattr(fb, "measure", measure)
    result = nb.diagnostic(tmp_path, RUN)
    assert (result["recorded"], result["action"], result["reason"]) == (recorded, action, reason)
    assert result["positive_gates"] == result["misses"] == 0
    assert result["audit_z"] == 1


def test_prior_nonreplication_can_veto_an_original_acceptance(tmp_path, history, monkeypatch):
    first, second = history["history"][:2]
    first["gate"].update(gain=.2, se=.1)
    first["audit"].update(gain=0, se=.1)
    first.update(active=engine.FOUNDER, decision="reverse")
    second["gate"].update(gain=.01, se=.1)
    second["audit"].update(gain=.2, se=.1)
    second.update(parent=engine.FOUNDER, active=second["proposed"], decision="accept")
    history.update(history=[first, second], decision="accept", answer={"program": second["proposed"]})
    persist(tmp_path, history)

    def measure(rows, year, parent, proposed):
        return dict(second["gate" if year == 2021 else "audit"], worst_drop=.1)

    monkeypatch.setattr(fb, "measure", measure)
    result = nb.diagnostic(tmp_path, RUN)
    assert result["reason"] == "gate_uncertain" and result["action"] == "reject"
    assert result["misses"] == result["positive_gates"] == 1
    assert result["gate_z"] == pytest.approx(1/3)


def test_incompatible_records_are_never_presented_as_decisions(tmp_path, history):
    for patch in (dict(status="failed"), dict(step="researcher"), dict(route="free"),
                  dict(history=[]), dict(snapshot="changed"), dict(governor="adaptive-v1")):
        persist(tmp_path, dict(history, **patch))
        with pytest.raises(ValueError):
            nb.diagnostic(tmp_path, RUN)
    for key, value in (("gain", 2), ("n", 1), ("year", 2025)):
        bad = deepcopy(history)
        bad["history"][-1]["gate"][key] = value
        persist(tmp_path, bad)
        with pytest.raises(ValueError):
            nb.diagnostic(tmp_path, RUN)
    with pytest.raises(ValueError):
        nb.diagnostic(tmp_path, "../invalid")


def test_private_review_requires_the_owning_desktop_session(tmp_path, history, monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi import FastAPI, HTTPException
    from fastapi.testclient import TestClient
    from backend.web_v2 import evidence_api as api

    async def fake_session(request, session_id, *, online):
        if request.headers.get("x-session-access-token") != "qa":
            raise HTTPException(401)
        return tmp_path, "owner"

    monkeypatch.setattr(api, "_session", fake_session)
    monkeypatch.setattr(api.online_access, "online", lambda: False)
    monkeypatch.setenv("WEBUI_V2_MODE", "local")
    monkeypatch.setenv("VENUS_EVIDENCE_DESKTOP", "1")
    site = FastAPI()
    site.include_router(api.router, prefix="/api/chat")
    url = "/api/chat/sessions/first/evidence"
    suffix = "/" + RUN + "/diagnostic"
    headers = {"X-Session-Access-Token": "qa"}
    with TestClient(site, base_url="http://127.0.0.1:8123", client=("127.0.0.1", 17777)) as client:
        assert client.get(url + suffix).status_code == 401
        assert client.get(url + suffix, headers={**headers, "Origin": "https://other.example"}).status_code == 403
        assert client.get(url, headers=headers).json()["diagnostics"] is True
        from hashlib import sha256
        key = sha256(json.dumps(["desktop", "owner", "first"]).encode()).hexdigest()
        persist(tmp_path / "evidence-notebooks" / key, history)
        resp = client.get(url + suffix, headers=headers)
        assert resp.status_code == 200 and resp.json() == nb.diagnostic(tmp_path, RUN)
        assert resp.headers["cache-control"] == "private, no-store"
        assert client.get(url.replace("first", "second") + suffix, headers=headers).status_code == 404
        monkeypatch.delenv("VENUS_EVIDENCE_DESKTOP")
        assert client.get(url + suffix, headers=headers).status_code == 404
        monkeypatch.setattr(api.online_access, "online", lambda: True)
        monkeypatch.setattr(api, "_free_binding", lambda name: "free-test")
        monkeypatch.setenv("VENUS_EVIDENCE_FREE_MODEL", "free-test")
        assert client.get(url + suffix, headers=headers).status_code == 404
