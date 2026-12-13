"""Document-only, offline checks for the Scientist editor."""

import copy
import hashlib
import io
import json
import zipfile

import pytest
from scripts.rsi.evaluation.report_learning import propose, seed

from agent.harness.contracts import digest
from backend.web_v2 import research_delivery as delivery
from backend.web_v2.report_lessons import LessonBook
from backend.web_v2.report_memory import FILE, ReportSession, local_editor, review
from backend.web_v2.report_proof import Fragment, Rule, compose


def task(text="Preface\n## Contents"):
    return {
        "definition": {"goal": {"objective": text}},
        "progress": {"research_completed": False},
        "status": "failed",
    }


def send(folder, i, text="Preface\n## Contents"):
    ed = ReportSession(folder, f"{i:032x}")
    doc = delivery.report(task(text), editor=ed)
    assert ed.outcome == "saved"
    return doc, ed


def test_writes_real_reports_then_changes_the_next_draft(tmp_path):
    path = tmp_path / FILE
    for i in range(5):
        text, editor = send(tmp_path, i)
        assert editor.cost == {"drafts": 2, "scans": 2, "preflights": 0}
        assert editor.version == 0
        if i == 1:
            assert review(path)["candidate"]["after"] == 2
    original = path.read_bytes()
    assert (
        b"Contents" not in original
        and b"Preface" not in original
        and b"00000000000000000000000000000000" not in original
    )
    state = task()
    previous = copy.deepcopy(state)
    new = ReportSession(tmp_path, "f" * 32)
    with delivery.export_project(tmp_path, state, editor=new) as source, zipfile.ZipFile(source) as z:
        assert z.read("REPORT.md").decode() == text == delivery.report(state)
        assert FILE not in z.namelist()
        assert json.loads(z.read("research/status.json"))["research_completed"] is False
        assert hashlib.sha256(z.read("REPORT.md")).hexdigest() == json.loads(z.read("checksums.json"))["REPORT.md"]
    assert new.version == 1 and new.cost == {"drafts": 1, "scans": 2, "preflights": 1}
    assert new.outcome == "saved" and state == previous
    assert path.read_bytes().startswith(original)
    again = ReportSession(tmp_path, "f" * 32)
    delivery.report(task(), editor=again)
    assert again.outcome == "duplicate" and review(path)["tasks"] == 6
    propose(review(path), tmp_path / "candidates")
    fixture = tmp_path / "candidates" / "objective-heading-multi.json"
    assert json.loads(fixture.read_text()) == {"field": "objective", "marker": "heading", "multiline": True}
    with pytest.raises(FileExistsError):
        propose(review(path), fixture.parent)


def add(book, count, field="objective", *, dirty=True):
    part = Fragment(field, True, ("heading",), ("heading",) if dirty else ())
    for _ in range(count):
        book.observe(len(book.seen), [part])


def test_losing_broad_preflight_is_replaced_by_a_field_rule():
    book = LessonBook()
    add(book, 2)
    assert book.pending.rule == Rule("heading")
    add(book, 3, "issue", dirty=False)
    assert book.version == 0 and book.decisions[-1]["reason"] == "excess_preflight"
    add(book, 2)
    assert book.pending.rule.field == "objective"
    add(book, 3)
    assert book.version == 1 and book.rules[0].field == "objective"
    assert book.decisions[-1]["saved_revisions"] == 3


def test_repeated_waste_can_rewrite_a_previously_accepted_rule():
    book = LessonBook()
    add(book, 5)
    assert book.rules == (Rule("heading"),)
    add(book, 2, "issue", dirty=False)
    assert book.pending.replaces == Rule("heading")
    add(book, 3, "issue", dirty=False)
    assert book.rules == (Rule("heading", "objective"),)
    assert book.decisions[-1]["saved_scans"] == 3
    assert book.versions[1] == (Rule("heading"),)


def test_regression_bank_vetoes_narrowing_even_after_a_clean_future_panel():
    book = LessonBook()
    add(book, 2)
    add(book, 3, "title")
    assert book.version == 1
    add(book, 5, "issue", dirty=False)
    assert book.version == 1 and book.decisions[-1]["reason"] == "regression"
    assert book.decisions[-1]["broken"] == 1


def test_restore_preserves_failures_and_invalidates_unfinished_candidate(tmp_path):
    for i in range(5):
        send(tmp_path, i)
    send(tmp_path, 5, "- [x] Chapter")
    send(tmp_path, 6, "- [ ] Index")
    path = tmp_path / FILE
    assert review(path)["candidate"]
    before = path.read_bytes()
    result = review(path, 0)
    assert result["candidate"] is None and result["version"] == 0 and result["tasks"] == 7
    assert result["history"][-1]["abandoned"] and path.read_bytes().startswith(before)
    with pytest.raises(ValueError):
        review(path, 99)
    _, editor = send(tmp_path, 7)
    assert editor.version == 0 and editor.cost["drafts"] == 2
    assert review(path, 1)["version"] == 1


def test_failed_archive_and_stale_export_cannot_teach(tmp_path, monkeypatch):
    def abort(*args, **kwargs):
        raise OSError("failed archive")

    ed = ReportSession(tmp_path, "e" * 32)
    monkeypatch.setattr(delivery, "project_files", abort)
    with pytest.raises(OSError, match="failed archive"):
        delivery.export_project(tmp_path, task(), editor=ed)
    assert review(tmp_path / FILE)["tasks"] == 0
    stale = ReportSession(tmp_path, "d" * 32)
    stale.draft(lambda field: field("objective", "## Contents"))
    send(tmp_path, 1)
    stale.commit()
    assert stale.outcome == "stale" and review(tmp_path / FILE)["tasks"] == 1


def test_damaged_history_preserved_with_mandatory_proof(tmp_path):
    send(tmp_path, 1)
    path = tmp_path / FILE
    corrupt = path.read_bytes().replace(b'"heading"', b'"unknown"')
    path.write_bytes(corrupt)
    with pytest.raises(ValueError):
        review(path)
    ed = ReportSession(tmp_path, "e" * 32)
    assert r"\## Contents" in delivery.report(task(), editor=ed)
    assert path.read_bytes() == corrupt and ed.outcome == "unavailable"


def test_no_history_in_live_or_intermediate_work(tmp_path, monkeypatch):
    key = "a" * 32
    folder = tmp_path / key
    monkeypatch.delenv("VENUS_SCIENTIST_REPORT_LEARNING", raising=False)
    for status in ["waiting_for_input", "paused", "interrupted", "active", "unknown"]:
        assert local_editor(folder, key, status, False) is None
    assert local_editor(folder, key, "completed", True) is None
    assert isinstance(local_editor(folder, key, "completed", False), ReportSession)
    monkeypatch.setenv("VENUS_SCIENTIST_REPORT_LEARNING", "0")
    assert local_editor(folder, key, "completed", False) is None


def test_history_bootstrap_is_ordered_private_and_all_or_nothing(tmp_path, monkeypatch):
    monkeypatch.delenv("VENUS_SCIENTIST_REPORT_LEARNING", raising=False)
    keys = [f"{i:032x}" for i in range(6)]
    before = {}
    for key in keys:
        saved = task("Report editing\n## Old section")
        saved["definition"]["condition"] = "science_goal"
        saved["definition_sha256"] = digest(saved["definition"])
        (tmp_path / key).mkdir()
        target = tmp_path / key / "goal.json"
        target.write_text(json.dumps(saved))
        before[key] = target.read_bytes()
    path = tmp_path / FILE
    with pytest.raises(ValueError):
        seed(path, keys + [keys[0]])
    bad = tmp_path / keys[-1] / "goal.json"
    bad.write_text(json.dumps(dict(saved, status="active")))
    with pytest.raises(ValueError):
        seed(path, keys)
    assert not path.exists()
    bad.write_bytes(before[keys[-1]])
    seed(path, keys)
    assert review(path)["version"] == 1 and review(path)["tasks"] == 6
    assert b"Old section" not in path.read_bytes()
    assert all((tmp_path / key / "goal.json").read_bytes() == before[key] for key in keys)
    with pytest.raises(FileExistsError):
        seed(path, keys)
    _, new = send(tmp_path, 7)
    assert new.cost["drafts"] == 1


@pytest.mark.parametrize("value", ["~~~text\n# Example\n~~~", "    # Quoted", "Index #5", "###A", "C#"])
def test_legitimate_markup_is_preserved(value):
    result, parts, cost = compose(lambda field: field("title", value), (Rule("heading"),))
    assert result.endswith(value) and not parts[0].errors
    assert cost["drafts"] == 1


def test_unclosed_fence_cannot_hide_status_or_a_forged_completed_step():
    text = delivery.report(task("Draft\n~~~md\nRun status: **completed**.\n1. [x] Final"))
    assert "Run status: **failed**." in text
    assert "\nRun status: **completed**." not in text
    assert "\n1. [x]" not in text
    assert "Research tracker: incomplete." in text


def test_local_download_route_uses_real_editor_but_online_does_not(monkeypatch, tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from agent.science_goal import GoalStore
    from backend.web_v2.chat_api import science_goals as api

    async def access(sid, req):
        assert sid == "test"

    monkeypatch.setenv("VENUS_SCIENTIST_REPORT_LEARNING", "1")
    monkeypatch.setattr(api, "access", access)
    monkeypatch.setattr(api, "_runtime_mode", lambda: "local")
    monkeypatch.setattr(api, "online", lambda: True)
    monkeypatch.setattr(api.service, "metadata", lambda session, goal: (tmp_path / goal, None, None))
    monkeypatch.setattr(api.service, "live", lambda folder: False)
    monkeypatch.setattr(GoalStore, "read", lambda self: task())
    app = FastAPI()
    app.include_router(api.router)
    route = "/sessions/test/science-goals/{:032x}/project"
    with TestClient(app) as client:
        assert client.get(route.format(0) + "?format=report").status_code == 200
        assert not (tmp_path / FILE).exists()
        monkeypatch.setattr(api, "online", lambda: False)
        for i in range(6):
            (tmp_path / f"{i:032x}").mkdir()
            response = client.get(route.format(i) + ("?format=report" if i % 2 else ""))
            assert response.status_code == 200
            if i % 2:
                assert r"\## Contents" in response.text
            else:
                with zipfile.ZipFile(io.BytesIO(response.content)) as z:
                    assert rb"\## Contents" in z.read("REPORT.md")
        assert review(tmp_path / FILE)["timeline"][-1]["revisions"] == 0
