"""Optional offline browser integration for the research notebook.

Requires a built frontend, Playwright for Python, Chromium, FastAPI and uvicorn.
Example from the repository root:

    python scripts/evidence_lab/browser_smoke.py --dist frontend/dist \
        --screenshots /tmp/notebook-qa --replay /path/to/completed-report.zip

Uses synthetic credentials and responses inside a temporary loopback server.
Optional replay archives are read-only. No provider account or chat store is used.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import secrets
import socket
import sys
from tempfile import TemporaryDirectory
import threading
import time
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from playwright.sync_api import expect, sync_playwright
import uvicorn

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]
from agent.scientist.evidence_lab import notebook
from backend.web_v2 import evidence_api

SID = "a" * 32
OWNER = "synthetic-visitor"
CHAT = dict(session_id=SID, chat_mode="science_agent", history_size=1, has_content=True,
            title="Offline browser test", status="completed", model_name="test",
            created_at="2026-01-01T00:00:00Z")
EXECUTION = dict(default=dict(harness="codex", model_id="test"), shared_default_model="test",
                 combinations=[], models=[], harnesses=[])


def verified_members(path):
    """Validate the whole archive in memory without extracting user-provided paths."""
    with ZipFile(path) as archive:
        entries = archive.infolist()
        if len(entries) > 100 or sum(e.file_size for e in entries) > 16 * 1024**2:
            raise ValueError("Expected one small notebook lineage")
        manifest = json.loads(archive.read("manifest.json"))
        if len(entries) != len(manifest) + 1 or set(archive.namelist()) != {*manifest, "manifest.json"}:
            raise ValueError("Unexpected, missing or duplicate ZIP entry")
        data = {name: archive.read(name) for name in manifest}
        if {name: sha256(raw).hexdigest() for name, raw in data.items()} != manifest:
            raise ValueError("Invalid ZIP manifest")
        return data


def stage_replay(root, data):
    """Copy only known artifacts under validated IDs. Preserve the original bytes."""
    key = sha256(json.dumps(["desktop", OWNER, SID]).encode()).hexdigest()
    directory = root / "evidence-notebooks" / key
    records = []
    prefix = ""
    for step in ("researcher", "scientist", "scientist", "scientist", "agent"):
        run = json.loads(data[prefix + "run.json"])
        if (run["status"] != "complete" or run["step"] != step or run["route"] != "desktop"
                or run["topic"] not in notebook.engine.TOPICS or not notebook.ID.fullmatch(run["id"])):
            raise ValueError("Expected a completed three-round desktop notebook")
        if records and (records[-1]["parent_id"] != run["id"] or records[0]["topic"] != run["topic"]):
            raise ValueError("Invalid parent or inconsistent topic")
        target = directory / run["id"]
        target.mkdir(parents=True)
        for artifact in notebook.ARTIFACTS:
            if prefix + artifact in data:
                (target / artifact).write_bytes(data[prefix + artifact])
        records.append(run)
        prefix = f"history/{run['parent_id']}/"
    if records[-1]["parent_id"] is not None:
        raise ValueError("Incomplete lineage")
    return records


class FakeModel:
    def __init__(self):
        self.calls = []
        self.started = threading.Event()
        self.resume = threading.Event()

    def __call__(self, receipt, prompt, fields, *, evidence):
        assert evidence and "Synthetic chat message" not in prompt
        step = receipt["stage"]
        self.calls.append(step)
        receipt.update(total_tokens=77, actual_model="SIMULATED")
        data = json.loads(prompt.split("\nEvidence:\n")[1])
        if step == "agent":
            self.started.set()
            if not self.resume.wait(30):
                raise TimeoutError("Browser failed to reload during the first step")
        reply = {k: f"Simulated response for testing only, {k}." for k in fields}
        if step == "scientist":
            # The second attempt deliberately duplicates the first policy.
            turn = 0 if self.calls.count(step) == 2 else len(data["prior_trials"])
            probe = ["words+question", "field+colon", "question+colon"][turn]
            reply["program"] = json.dumps({
                "partitions": ["field+words", "words+colon", "field+question", probe],
                "quantile": 0.32 + turn / 10, "risk": 0.7, "threshold": 0.6, "prior": 21,
            })
        if step == "researcher":
            assert len(data["context"]["final_scores"]) == 4
        return json.dumps(reply)


def build_site(dist, replay):
    site = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    site.include_router(evidence_api.router, prefix="/api/chat")
    message = "Offline archive replay" if replay else "Synthetic chat message"
    if replay:
        @site.middleware("http")
        async def read_only(request, call_next):
            if request.method != "GET":
                return Response(status_code=405)
            return await call_next(request)

    site.mount("/assets", StaticFiles(directory=dist / "assets"))

    @site.get("/en/agent/chat/{sid}")
    def index(sid: str):
        return FileResponse(dist / "index.html")

    @site.get("/api/{rest:path}")
    def stub(rest: str):
        return {
            "runtime-config": {"mode": "local"},
            "chat/quota": {"enforced": False, "mode": "local"},
            "chat/agent-execution-options": EXECUTION,
            "chat/sessions": {"sessions": [CHAT]},
            "chat/science-goals/catalog": {"cases": [], "execution": EXECUTION},
            "quota": {"mode": "local", "enforced": False, "used": 0, "remaining": 3, "limit": 3},
            "report/jobs": {"items": []},
            "report/options": {"online": False, "models": [], "analyses": []},
            f"chat/sessions/{SID}/science-goals": {"goals": []},
            f"chat/sessions/{SID}": dict(
                CHAT, history=[dict(role="user", content=message)],
                conversation_log=[], tool_executions=[], clarification_questions=[], plan=[], waiting_for="",
            ),
        }.get(rest, {})

    return site


@contextmanager
def private_server(root, dist, fake, token, replay, governor):
    async def session(sid):
        if sid != SID:
            raise HTTPException(404)
        return dict(session_id=sid, owner_key=OWNER)

    def require_token(row, request):
        if request.headers.get("x-session-access-token") != token:
            raise HTTPException(401)

    shared = SimpleNamespace(_get_session_or_404=session, _assert_session_access=require_token,
                             _assert_session_token=require_token, _runtime_mode=lambda: "local")
    runtime = SimpleNamespace(_SESSION_DB_PATH=root / "sessions.sqlite3")
    modules = {"backend.web_v2.chat_api": SimpleNamespace(_shared=shared),
               "backend.web_v2.chat_api._hooks_runtime": runtime}
    with (
        patch.dict(sys.modules, modules),
        patch.dict(os.environ, WEBUI_V2_MODE="local", VENUS_EVIDENCE_DESKTOP="1",
                   VENUS_EVIDENCE_QUEUE="", VENUS_EVIDENCE_GOVERNOR=governor),
        patch.object(evidence_api.online_access, "online", return_value=False),
        patch.object(evidence_api, "_free_complete", side_effect=AssertionError("No online calls")),
        patch.object(notebook.desktop, "request", fake),
        socket.socket() as sock,
    ):
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        config = uvicorn.Config(build_site(dist, replay), host="127.0.0.1", port=port,
                                log_level="warning", proxy_headers=False, access_log=False)
        server = uvicorn.Server(config)
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(.1)
            assert server.started
            yield f"http://127.0.0.1:{port}"
        finally:
            fake.resume.set()
            server.should_exit = True
            thread.join(12)
            assert not thread.is_alive()


def download(page, record, label):
    with page.expect_download() as got:
        record.locator("button", has_text=label).click()
    return verified_members(got.value.path())


def screenshot(page, output, name):
    if output:
        output.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=output / f"{name}.png")


def exercise(page, dialog, fake, output):
    history = dialog.locator("details")
    first = history.first

    def button(key):
        return dialog.locator(f"[data-step={key}]")

    def step(key, status="Complete"):
        before = history.count()
        button(key).click()
        expect(history).to_have_count(before + 1, timeout=12000)
        expect(first.locator("summary")).to_contain_text(status)
        expect(first).to_contain_text("77 tokens")

    expect(button("researcher")).to_be_disabled()
    button("agent").click()
    assert fake.started.wait(8)
    page.reload()
    expect(first.locator("summary")).to_contain_text("Running")
    expect(button("agent")).to_be_disabled()
    fake.resume.set()
    expect(first.locator("summary")).to_contain_text("Complete", timeout=15000)
    step("scientist")
    step("scientist", "Failed")
    expect(first).to_contain_text("evaluation_failed")
    failures = download(page, first, "Download failure")
    failed = json.loads(failures["run.json"])
    assert failed["status"] == "failed" and "usage.json" in failures
    screenshot(page, output, "synthetic-failure")
    step("scientist")
    step("scientist")
    expect(button("scientist")).to_be_disabled()
    expect(dialog).to_contain_text("All three rounds are complete")
    step("researcher")
    data = download(page, first, "Download report")
    assert "Common held-out year" in data["README.md"].decode()
    assert len(json.loads(data["run.json"])["final"]) == 4
    assert sum(k.endswith("run.json") for k in data) == 5
    assert not any(failed["id"] in k for k in data)
    assert "sources.csv" in data and "predictions.json" in data
    page.reload()
    expect(history).to_have_count(6)
    expect(button("scientist")).to_be_disabled()
    screenshot(page, output, "synthetic-report")
    assert fake.calls == ["agent"] + ["scientist"] * 4 + ["researcher"]


def inspect_replay(page, dialog, records, data, output):
    topic = records[0]["topic"]
    dialog.locator("#notebook-topic").select_option(topic)
    history = dialog.locator("details")
    expect(history).to_have_count(len(records))
    expect(dialog.locator("[data-step=researcher]")).to_be_enabled()
    # Older archives predate the public generation field. Their G3 parent must
    # still prevent a fourth round once the notebook finishes loading.
    expect(dialog.locator("#notebook-parent")).to_have_value(records[1]["id"])
    expect(history.nth(1).locator("summary")).to_contain_text("Scientist G3")
    expect(dialog.locator("[data-step=scientist]")).to_be_disabled()
    stem = f"replay-{topic}-{records[0]['id'][:7]}"
    for i, record in enumerate(records):
        current = history.nth(i)
        summary = current.locator("summary")
        expect(summary).to_contain_text(record["id"][:7])
        if i:
            summary.click()
        expect(current.locator("p").first).to_be_visible()
        expect(current.locator("p").first).to_have_text(record["summary"])
        if record["total_tokens"] is not None:
            expect(current).to_contain_text(f"{record['total_tokens']:,} tokens")
        if i == 0:
            screenshot(page, output, stem)
            assert download(page, current, "Download report") == data
            expect(current.locator("button")).to_be_enabled()
        elif record["step"] == "scientist":
            if record.get("governor") in ("adaptive-v1", "learning-v1"):
                expect(current.get_by_text("Review decision offline", exact=True)).to_have_count(0)
            else:
                current.get_by_text("Review decision offline", exact=True).click()
                expect(current).to_contain_text("Adaptive review")
            if i == 1:
                screenshot(page, output, f"{stem}-scientist")
        summary.click()


def check(browser, args, archive=None, governor="original"):
    data = verified_members(archive) if archive else None
    fake = FakeModel()
    token = secrets.token_hex(24)
    with TemporaryDirectory(prefix="qa-notebook-") as temp:
        root = Path(temp)
        records = stage_replay(root, data) if archive else []
        with private_server(root, args.dist, fake, token, bool(archive), governor) as origin:
            page = browser.new_page(viewport=dict(width=1300, height=880),
                                    accept_downloads=True, service_workers="block")
            errors, events = [], []
            page.on("pageerror", lambda err: errors.append(str(err)))

            def response(r):
                if "/evidence" in r.url:
                    events.append((r.request.method, r.status))

            page.on("response", response)
            page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(origin + "/") else r.abort())
            stored = json.dumps({SID: {"token": token}})
            page.add_init_script(f"localStorage.setItem('vf2_chat_session_token_map',{json.dumps(stored)})")
            page.set_default_timeout(15000)
            try:
                page.goto(origin + "/en/agent/chat/" + SID + "#research-notebook")
                dialog = page.locator("#research-notebook")
                dialog.wait_for()
                if archive:
                    inspect_replay(page, dialog, records, data, args.screenshots)
                    assert not fake.calls and all(method == "GET" for method, _ in events)
                else:
                    out = args.screenshots / governor if args.screenshots else None
                    exercise(page, dialog, fake, out)
                    if governor == "adaptive-v1":
                        expect(dialog.get_by_text("Review decision offline", exact=True)).to_have_count(0)
                        expect(dialog.get_by_text("Adaptive decision", exact=False)).to_have_count(3)
                    elif governor == "learning-v1":
                        expect(dialog.get_by_text("Review decision offline", exact=True)).to_have_count(0)
                        expect(dialog.get_by_text("Delayed feedback rule", exact=False)).to_have_count(3)
                        expect(dialog.get_by_text("No earlier follow-up was available.", exact=True)).to_have_count(2)
                        third = dialog.locator("details").nth(1)
                        third.locator("summary").click()
                        expect(third).to_contain_text("2021 follow-up")
                        third.locator("strong").scroll_into_view_if_needed()
                        screenshot(page, out, "third-round-feedback")
                assert not errors and events and all(code == 200 for _, code in events), (errors, events)
            finally:
                fake.resume.set()
                page.close()
    if archive:
        print(f"PASS offline replay {records[0]['topic']}: {len(records)} summaries, "
              f"{len(data)} matching ZIP members, GET only")
    else:
        print(f"PASS synthetic model ({governor}): reload during work, 3 rounds, 1 deliberate failure, 2 ZIPs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", type=Path, default=ROOT / "frontend/dist")
    parser.add_argument("--browser", help="Local Chromium executable. Defaults to Playwright Chromium.")
    parser.add_argument("--screenshots", type=Path, help="Optional output directory for screenshots")
    parser.add_argument("--replay", type=Path, action="append", default=[],
                        help="Completed desktop report ZIP. Repeat to inspect additional archives.")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Run without -O so integration assertions are enabled")
    if not (args.dist / "index.html").is_file():
        parser.error("Build the frontend first or provide --dist")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, executable_path=args.browser,
                                     args=["--disable-background-networking"])
        try:
            check(browser, args)
            check(browser, args, governor="adaptive-v1")
            check(browser, args, governor="learning-v1")
            for archive in args.replay:
                check(browser, args, archive)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
