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
