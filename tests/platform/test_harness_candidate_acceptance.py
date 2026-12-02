import json

import pytest
from scripts.harness import verify_candidate as verify


@pytest.mark.parametrize(("body", "code", "status"), [
    ("", 0, "failed"),
    ('<testcase name="required"><skipped/></testcase>', 0, "failed"),
    ('<testcase name="required"/>', 1, "failed"),
    ('<testcase name="required"/>', 0, "passed"),
])
def test_offline_gate_requires_executed_native_cases(tmp_path, body, code, status):
    xml = tmp_path / "native.xml"
    xml.write_text("<testsuite>" + body + "</testsuite>")
    assert verify.offline_result(xml, code)["status"] == status


@pytest.mark.parametrize(("live_status", "expected", "code"), [
    (None, "pending", 0), ("pending", "pending", 3), ("failed", "failed", 1), ("passed", "passed", 0),
])
def test_offline_pass_cannot_stand_in_for_live_acceptance(tmp_path, monkeypatch, live_status, expected, code):
    record = {"binary_sha256": "a"*64, "paths": {"codex_bin": "runtime/local/harnesses/codex/a"}}
    monkeypatch.setattr(verify.harnesses, "candidate_receipt", lambda *_: record)
    monkeypatch.setattr(verify, "offline", lambda *_: {"status": "passed", "tests": 2})
    async def live(*_):
        assert live_status is not None
        return {"status": live_status}
    monkeypatch.setattr(verify, "live", live)
    out = tmp_path / "result"
    args = ["codex", "0.173.0", "--root", str(tmp_path), "--output", str(out)]
    if live_status is not None:
        args.extend(["--live-model", "configured-free-model"])
    assert verify.main(args) == code
    report = json.loads((out / "report.json").read_text())
    assert report["status"] == expected and report["binary_sha256"] == record["binary_sha256"]


def test_candidate_change_during_acceptance_blocks_activation(tmp_path, monkeypatch):
    records = iter([{"binary_sha256": char*64, "paths": {"codex_bin": "bin/codex"}} for char in "ab"])
    monkeypatch.setattr(verify.harnesses, "candidate_receipt", lambda *_: next(records))
    monkeypatch.setattr(verify, "offline", lambda *_: {"status": "passed"})
    out = tmp_path / "result"
    assert verify.main(["codex", "0.173.0", "--output", str(out)]) == 1
    assert json.loads((out/"report.json").read_text())["status"] == "failed"
