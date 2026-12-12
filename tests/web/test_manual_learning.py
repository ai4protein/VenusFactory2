"""Offline tests of local help ranking, disjoint feedback, review and rollback."""

import json

import pytest
from scripts.rsi.evaluation import improve_manual as lab
from scripts.rsi.evaluation import manual_queue as queue

from mcp_tools.tools import manual_ranking as rank
from mcp_tools.tools import platform_manual as manual


@pytest.fixture(autouse=True)
def local(monkeypatch, tmp_path):
    monkeypatch.delenv(rank.ENV, raising=False)
    monkeypatch.setenv("VENUS_RUNTIME_ROOT", str(tmp_path / "runtime"))
    monkeypatch.setattr("mcp_tools.tools.runtime_tool_policy.is_online_mode", lambda: False)


def data(prefix="A"):
    return {
        p: [
            {
                "id": f"{prefix}-{p}-{k}-{lang}",
                "query": f"{prefix} {p} {k} {lang} file settings",
                "language": lang,
                "section": k,
                "anchors": ["header-0"],
            }
            for k in sorted(rank.TOPICS)
            for lang in rank.LANGUAGES
        ]
        for p in lab.COLLECTIONS
    }


def write_batch(batch, items):
    batch.mkdir(parents=True)
    for name, rows in items.items():
        lab.atomic(batch / f"{name}.json", rows)


def test_language_gate_checks_both_arms():
    rows = [{"id": "a", "language": "en"}, {"id": "b", "language": "zh"}, {"id": "c", "language": "zh"}]
    verdict = lab.gate({"a": 1, "b": 0, "c": 0}, {"a": 0, "b": 1, "c": 1}, rows)
    assert not verdict["accepted"] and verdict["reasons"] == ["en_first_regression"]
    assert verdict["lost"] == ["a"] and verdict["improved"] == ["b", "c"]
    assert lab.gate({"a": 1, "b": 0, "c": 0}, {"a": 1, "b": 1, "c": 0}, rows)["accepted"]


@pytest.mark.parametrize("change", ["alias", "duplicate", "target", "past", "missing", "bad_language", "oversized"])
def test_invalid_panels(change):
    cases = data()
    _, _, anchors = lab.inputs()
    target = cases["holdout"][0]
    prior = set()
    if change == "alias":
        target["query"] = cases["feedback"][0]["query"].upper() + " !!!"
    elif change == "duplicate":
        target["id"] = cases["validation"][1]["id"]
    elif change == "target":
        target["anchors"] = ["header-999"]
    elif change == "past":
        prior.add(lab.material(target))
    elif change == "missing":
        cases["validation"].pop()
    elif change == "bad_language":
        target["language"] = "auto"
    elif change == "oversized":
        target["query"] = "x" * 1001
    with pytest.raises(ValueError):
        lab.validate_panels(cases, anchors, prior)


def test_baseline_parity_and_scope(tmp_path, monkeypatch):
    before = manual.query_manual("files settings language", limit=8)
    explicit = manual.query_manual("files", section="library")
    _, corpus, _ = lab.inputs()
    doc = lab.profile(rank.baseline(), corpus)
    path = tmp_path / "active.json"
    lab.atomic(path, doc)
    monkeypatch.setenv(rank.ENV, str(path))
    after = manual.query_manual("files settings language", limit=8)
    assert after.pop("ranking_revision") == doc["sha256"]
    assert before == after
    assert manual.query_manual("files", section="library") == explicit
    assert "ranking_revision" not in manual.query_manual()
    monkeypatch.setattr("mcp_tools.tools.runtime_tool_policy.is_online_mode", lambda: True)
    online = manual.query_manual("files settings language", limit=8)
    assert "ranking_revision" not in online and online["results"] == before["results"]


@pytest.mark.parametrize("kind", ["checksum", "boolean", "large", "stale", "partial", "symlink", "relative"])
def test_invalid_projection_falls_back(kind, tmp_path, monkeypatch):
    expected = manual.query_manual("settings account")
    _, corpus, _ = lab.inputs()
    doc = lab.profile(rank.baseline(), corpus)
    path = tmp_path / "profile.json"
    if kind == "checksum":
        doc["weights"]["en"][0] = 16
    if kind == "boolean":
        doc["weights"]["en"][1] = True
        doc.pop("sha256")
        doc["sha256"] = lab.digest(doc)
    if kind == "stale":
        doc = lab.profile(rank.baseline(), dict(corpus, en="old"))
    lab.atomic(path, doc)
    if kind == "large":
        path.write_text("x" * 5000)
    if kind == "partial":
        path.write_text("{")
    if kind == "symlink":
        link = tmp_path / "link"
        link.symlink_to(path)
        path = link
    monkeypatch.setenv(rank.ENV, str(path if kind != "relative" else path.name))
    assert manual.query_manual("settings account") == expected


def test_only_eligible_slots_are_reordered():
    rows = [
        (1, {"section": k, "heading": "files", "content": body})
        for k, body in [("faq", "files"), ("other", "files"), ("agent", "files settings")]
    ]
    features = rank.vectorize(rows, {"files", "settings"}, {"agent": set(), "faq": set()}, manual._tokens)
    assert list(features) == [0, 2] and rank.order(features, rank.BASE) == [2, 0]


def test_interrupt_reserves_all_material_without_publishing(tmp_path, monkeypatch):
    state = tmp_path / "state"
    panels = data()
    old = lab.manage(state, "sync")

    def crash(*args):
        raise RuntimeError("simulated interruption")

    monkeypatch.setattr(lab, "develop", crash)
    with pytest.raises(RuntimeError):
        lab.learn(state, panels, 1)
    assert lab.manage(state, "status")["active"] == old["active"]
    with pytest.raises(ValueError, match="repeated"):
        lab.learn(state, panels, 1)
    assert lab.read(state / "event-00000001.json")["action"] == "interrupted"


def test_rejected_candidate_never_activates(tmp_path, monkeypatch):
    state = tmp_path / "state"
    prior = lab.manage(state, "sync")
    alternate = rank.baseline()
    alternate["en"][0] = 12
    monkeypatch.setattr(lab, "develop", lambda *args: (alternate, []))
    monkeypatch.setattr(lab, "playback", lambda rows, w, *args: ({r["id"]: int(w != alternate) for r in rows}, []))
    result = lab.learn(state, data(), 2)
    assert not result["holdout"]["accepted"] and result["active"] == prior["active"]
    with pytest.raises(ValueError, match="unapproved"):
        lab.manage(state, "rollback", lab.profile(alternate, lab.inputs()[1])["sha256"])


def test_promote_then_revert_and_repair_projection(tmp_path, monkeypatch):
    state = tmp_path / "state"
    prior = lab.manage(state, "sync")
    alternate = rank.baseline()
    alternate["zh"][3] = 5
    monkeypatch.setattr(lab, "develop", lambda *args: (alternate, []))
    monkeypatch.setattr(lab, "playback", lambda rows, w, *args: ({r["id"]: int(w == alternate) for r in rows}, []))
    approved = lab.learn(state, data(), 1)
    assert approved["active"] != prior["active"]
    snapshot = lab.read(state / "event-00000002.json")
    assert lab.manage(state, "rollback", prior["active"])["active"] == prior["active"]
    assert lab.manage(state, "rollback", approved["active"])["active"] == approved["active"]
    assert lab.read(state / "event-00000002.json") == snapshot
    (state / "active.json").write_text("{")
    assert lab.manage(state, "sync")["active"] == approved["active"]
    assert lab.manage(state, "status")["in_sync"]


def test_queue_seal_restart_and_tamper(tmp_path):
    inbox = tmp_path / "inbox"
    state = tmp_path / "state"
    batch = inbox / "001"
    write_batch(batch, data())
    assert queue.drain(inbox, state, 1)["processed"] == []
    queue.seal(batch)
    first = queue.drain(inbox, state, 1)
    assert len(first["processed"]) == 1
    assert queue.drain(inbox, state, 1)["skipped"] == 1
    (batch / "feedback.json").write_text("[]")
    with pytest.raises(ValueError, match="sealed"):
        queue.drain(inbox, state, 1)
    p = state / "event-00000001.json"
    altered = lab.read(p)
    altered["candidate"]["en"][0] += 1
    p.write_text(json.dumps(altered))
    with pytest.raises(ValueError, match="damaged"):
        lab.manage(state, "sync")


def test_only_one_writer(tmp_path):
    with lab.lock(tmp_path):
        with pytest.raises(BlockingIOError):
            lab.manage(tmp_path, "sync")


def test_second_playback_crash_keeps_reservation(tmp_path, monkeypatch):
    folder = tmp_path / "state"
    initial = lab.manage(folder, "sync")
    cases = data()
    monkeypatch.setenv(rank.ENV, "/original/config")
    before = manual.query_manual
    calls = 0

    def fail_during_replay(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == len(cases["holdout"]) + 2:
            raise RuntimeError("interrupted")
        return before(*args, **kwargs)

    monkeypatch.setattr(manual, "query_manual", fail_during_replay)
    with pytest.raises(RuntimeError, match="interrupted"):
        lab.learn(folder, cases, 1)
    assert lab.os.environ[rank.ENV] == "/original/config"
    assert [lab.read(p)["action"] for p in sorted(folder.glob("event-*.json"))] == ["reserve", "freeze", "interrupted"]
    assert lab.manage(folder, "status")["active"] == initial["active"]
    changed = data("next")
    changed["feedback"][0]["query"] = "Ａ！" + cases["holdout"][0]["query"][1:].upper() + "?"
    with pytest.raises(ValueError, match="repeated"):
        lab.learn(folder, changed, 1)
    assert lab.manage(folder, "status")["events"] == 3


def test_failed_switch_can_be_recovered_without_replay(tmp_path, monkeypatch):
    folder = tmp_path / "state"
    initial = lab.manage(folder, "sync")
    alternate = rank.baseline()
    alternate["zh"][3] = 5
    monkeypatch.setattr(lab, "develop", lambda *args: (alternate, []))
    monkeypatch.setattr(lab, "playback", lambda rows, w, *args: ({r["id"]: int(w == alternate) for r in rows}, []))

    def interrupted(*args):
        raise OSError("failed projection")

    with monkeypatch.context() as switch:
        switch.setattr(lab.os, "replace", interrupted)
        with pytest.raises(OSError, match="failed projection"):
            lab.learn(folder, data(), 1)
    path = folder / "active.json"
    monkeypatch.setenv(rank.ENV, str(path))
    pending = lab.manage(folder, "status")
    assert pending["active"] != initial["active"] and not pending["in_sync"]
    assert manual.query_manual("settings")["ranking_revision"] == initial["active"]
    assert lab.manage(folder, "sync")["in_sync"]
    assert manual.query_manual("settings")["ranking_revision"] == pending["active"]
    with monkeypatch.context() as switch:
        switch.setattr(lab.os, "replace", interrupted)
        assert lab.manage(folder, "sync")["events"] == 3
        with pytest.raises(OSError, match="failed projection"):
            lab.manage(folder, "rollback", initial["active"])
    assert not lab.manage(folder, "status")["in_sync"]
    assert manual.query_manual("settings")["ranking_revision"] == pending["active"]
    for invalid in (b"{", b"\xff", b"0" * 5000):
        path.write_bytes(invalid)
        assert not lab.manage(folder, "status")["in_sync"]
        assert "ranking_revision" not in manual.query_manual("settings")
        assert lab.manage(folder, "sync")["events"] == 4
        assert manual.query_manual("settings")["ranking_revision"] == initial["active"]


def test_queue_flags_unfinished_and_continues_with_fresh_material(tmp_path, monkeypatch):
    inbox = tmp_path / "inbox"
    state = tmp_path / "state"
    write_batch(inbox / "001", data())
    queue.seal(inbox / "001")

    def fail(*args):
        raise RuntimeError("interrupted")

    with monkeypatch.context() as run:
        run.setattr(lab, "develop", fail)
        with pytest.raises(RuntimeError):
            queue.drain(inbox, state, 1)
    write_batch(inbox / "002", data("B"))
    queue.seal(inbox / "002")
    result = queue.drain(inbox, state, 1)
    assert len(result["processed"]) == 1
    assert result["interrupted"] == [lab.read(state / "event-00000000.json")["sha256"]]
    (state / "active.json").write_text("{")
    assert queue.drain(inbox, state, 1)["skipped"] == 2
    assert lab.manage(state, "status")["in_sync"]
    assert lab.manage(state, "status")["events"] == 5


def test_report_does_not_read_pending_questions(tmp_path):
    from scripts.rsi.evaluation.manual_report import report

    inbox = tmp_path / "inbox"
    state = tmp_path / "state"
    write_batch(inbox / "001", data())
    queue.seal(inbox / "001")
    queue.drain(inbox, state, 1)
    write_batch(inbox / "pending", data("next"))
    queue.seal(inbox / "pending")
    # Even malformed pending questions must not enter a retrospective report.
    (inbox / "pending" / "holdout.json").write_text("{")
    before = {p.name: p.read_bytes() for p in state.glob("*.json")}
    result = report(inbox, state)
    assert list(result["panels"]) == ["001"] and result["retrospective"]
    assert result["combined"]["overall"]["baseline"]["n"] == 14
    assert len(result["combined"]["by_section"]) == 7
    assert {p.name: p.read_bytes() for p in state.glob("*.json")} == before
    (inbox / "001" / "feedback.json").write_text("[]")
    with pytest.raises(ValueError, match="sealed"):
        report(inbox, state)
    (inbox / "001" / "READY.json").rename(inbox / "001" / "inactive")
    with pytest.raises(ValueError, match="missing"):
        report(inbox, state)


def test_report_shows_regressions_hidden_in_overall_gain():
    from scripts.rsi.evaluation.manual_report import compare

    rows = [
        {"id": k, "section": topic, "language": "en"} for k, topic in zip("abc", ["faq", "start", "start"], strict=True)
    ]
    result = compare(rows, {"a": 1, "b": 3, "c": 0}, {"a": 0, "b": 1, "c": 1})
    assert result["overall"]["gained_first"] == 2
    assert result["overall"]["lost_first"] == 1
    assert result["overall"]["declines"] == []
    assert result["by_section"]["faq"]["declines"] == ["first", "top3", "rr6"]


def test_watch_survives_report_lock(tmp_path, monkeypatch, capsys):
    from contextlib import ExitStack
    from types import SimpleNamespace

    state = tmp_path / "state"
    inbox = tmp_path / "inbox"
    write_batch(inbox / "001", data())
    queue.seal(inbox / "001")
    args = ["manual_queue", "run", str(inbox), "--state", str(state), "--rounds", "1"]
    with ExitStack() as stack:
        stack.enter_context(lab.lock(state))
        monkeypatch.setattr("sys.argv", args)
        with pytest.raises(SystemExit) as err:
            queue.main()
        assert err.value.code == 2
        capsys.readouterr()
        waits = []

        def pause(seconds):
            waits.append(seconds)
            if len(waits) == 1:
                assert not list(state.glob("event-*.json"))
                stack.close()
            else:
                raise KeyboardInterrupt

        monkeypatch.setattr("sys.argv", [*args, "--watch-seconds", "10"])
        monkeypatch.setattr(queue, "time", SimpleNamespace(sleep=pause))
        with pytest.raises(KeyboardInterrupt):
            queue.main()

    assert waits == [10, 10]
    assert len(json.loads(capsys.readouterr().out)["processed"]) == 1
    assert lab.manage(state, "status")["events"] == 3
    assert queue.drain(inbox, state, 1)["skipped"] == 1


def test_watch_does_not_swallow_other_io_errors(tmp_path, monkeypatch):
    def failed(*args):
        raise BlockingIOError("unrelated I/O failure")

    monkeypatch.setattr(queue, "drain", failed)
    monkeypatch.setattr(
        "sys.argv", ["manual_queue", "run", str(tmp_path), "--state", str(tmp_path), "--watch-seconds", "10"]
    )
    monkeypatch.setattr(queue.time, "sleep", lambda _: pytest.fail("unexpected retry"))
    with pytest.raises(SystemExit) as err:
        queue.main()
    assert err.value.code == 2


@pytest.mark.parametrize("key", ["sha256", "weights"])
def test_projection_with_duplicate_keys_is_ignored(tmp_path, monkeypatch, key):
    folder = tmp_path / "state"
    initial = lab.manage(folder, "sync")
    path = folder / "active.json"
    path.write_text('{"' + key + '":null,' + path.read_text()[1:])
    monkeypatch.setenv(rank.ENV, str(path))
    assert not lab.manage(folder, "status")["in_sync"]
    assert "ranking_revision" not in manual.query_manual("account settings")
    assert lab.manage(folder, "sync") == initial
    assert manual.query_manual("account settings")["ranking_revision"] == initial["active"]
