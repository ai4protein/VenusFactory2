"""Offline governance checks with synthetic trials and topic counts only."""
from itertools import permutations
import json

import pytest

from scripts.evidence_lab import check_governance as check


@pytest.mark.parametrize("missing", ["locked.json", "results.json"])
def test_guard_precedes_input_reads(tmp_path, missing):
    for name in {"locked.json", "results.json"} - {missing}:
        (tmp_path / name).write_bytes(b"not JSON")
    with pytest.raises(ValueError, match=missing):
        check.verify(tmp_path)


def answer(plan):
    return json.dumps({"hypothesis": "a", "rationale": "b", "falsifier": "c", "program": json.dumps(plan)})


def test_response_validation():
    valid = dict(gate=-10000, audit=-1000, carry=100, penalty=-100)
    assert check.proposal({"raw": answer(valid)}) == (valid, None)
    for changes in ({"penalty": -101}, {"carry": True}, {"gate": 1001}, {"other": 1}, {"audit": .25}):
        assert check.proposal({"raw": answer(dict(valid, **changes))}) == (None, "invalid_program")
    assert check.proposal({"error": "transport_exception"}) == (None, "transport_exception")


def test_disagreement_penalty_and_boundary():
    assert check.choose(check.INITIAL, 0, .04) == "reject"
    assert check.choose(check.INITIAL, .01, 0) == "rollback"
    assert check.choose(check.INITIAL, .01, .01) == "accept"
    assert check.choose(dict(check.INITIAL, penalty=50), .03, .01) == "rollback"
    assert check.choose(dict(check.INITIAL, penalty=-50), .03, -.01) == "accept"


def test_costs_by_error_type():
    result = check.profile(check.INITIAL, [(.5, .25, -.5, 0)])
    expected = {"false_reject": 0, "false_rollback": 0, "false_accept": 0}
    for gate, audit, gain in permutations((.5, .25, -.5, 0), 3):
        if gate <= 0 and gain > 0:
            expected["false_reject"] += gain
        elif gate > 0 and audit <= 0 and gain > 0:
            expected["false_rollback"] += gain
        elif gate > 0 and audit > 0 and gain < 0:
            expected["false_accept"] -= gain
    for err, cost in expected.items():
        assert result["contributions"][err] == pytest.approx(cost / 24)
    assert result["regret"] == pytest.approx(sum(expected.values()) / 24)
    assert sum(result["counts"].values()) == 24


def test_gate_update_uses_incumbent_and_preserves_failure():
    old = dict(check.INITIAL, gate=1000)
    proposed = dict(check.INITIAL, gate=-10000, audit=-1000)
    mixed = [(.03, .04, .05, -.01)]
    step = check.advance(old, proposed, None, [mixed, mixed])
    assert step["action"] == "reject" and step["after"] == old
    assert check.choose(proposed, *(v["gain"] for v in step["evidence"])) == "accept"
    paths = {(1, "history"): [step]}
    assert check.select(paths, "direct", 1, 1) == proposed
    assert check.select(paths, "history", 1, 1) == old
    failed = check.advance(old, None, "invalid_program", [])
    assert failed["after"] == old and "blocks" not in check.visible(failed)


def test_family_deletions_and_direction():
    delta = (.2, -.3, -.5, .0, .1, .2)
    result = check.directed(delta, "reject")
    assert result["regret"][0] == pytest.approx(.5 / 6)
    assert result["regret"][1:] == pytest.approx([(.5 - max(0, d)) / 5 for d in delta])
    assert check.directed(delta, "accept")["regret"][0] == pytest.approx(.8 / 6)
    assert sum(result["actions"].values()) == sum(result["errors"].values()) == 120


def test_synthetic_receipts_and_annual_contrasts():
    calls = {}
    for c in check.CHAINS:
        for arm in check.ARMS:
            previous = []
            for g in range(1, 5):
                key = check.call_name(c, arm, g)
                payload = dict(chain=c, round=g, current=check.INITIAL,
                               history=previous if arm == "history" else [])
                calls[key] = dict(prompt="synthetic\n" + json.dumps(payload), raw=answer(check.INITIAL))
                detail = dict.fromkeys(check.ERRORS, 0.0)
                previous.append(dict(before=check.INITIAL, proposal=check.INITIAL, action="reject",
                                     blocks=[dict(gain=0.0, old=detail, new=detail)] * 2))
    paths, decisions = check.replay(calls, [[(.1, .1, .2, .2)]] * 8)
    assert len(calls) == 42 and len(decisions) == 48
    rows = [dict(family=f, topic=f, n=100, budget=20, positives=10, parent=2, proposal=3) for f in "abcdef"]
    rows.append(dict(rows[0], topic="extra", proposal=5))
    result = check.analysis(rows, paths)
    assert len(result["panels"]) == 180 and len(result["contrasts"]) == 11
    assert result["contrasts"]["keep"]["pp"] == pytest.approx(70 / 6)
    assert result["contrasts"]["replace"]["pp"] == 0
    assert result["contrasts"]["acceleration"]["pp"] == 0
    assert set(k for k, v in result["contrasts"].items() if "simultaneous" in v) == {"initial", "state", "direct"}
    calls["g4-c3-state"]["prompt"] = 'bad\n{}'
    with pytest.raises(ValueError, match="prompt"):
        check.replay(calls, [[(.1, .1, .2, .2)]] * 8)


def test_synthetic_seal_rejects_changed_receipts(tmp_path):
    folder = tmp_path / "docs/rsi/screening-study/governance"
    (folder / "calls").mkdir(parents=True)
    (folder.parent / "external").mkdir()

    def write(path, value):
        raw = json.dumps(value).encode()
        path.write_bytes(raw)
        return check.sha(raw)

    inputs = {p.relative_to(tmp_path).as_posix(): write(p, {}) for p in (
        folder / "PROTOCOL.md", folder.parent / "locked.json", folder.parent / "external/cohorts.json")}
    receipts = {}
    for g in range(1, 5):
        for c in range(1, 7):
            arms = ("state", "history") if (g + c) % 2 == 0 else ("history", "state")
            for arm in (arms if g > 1 else ("shared",)):
                key = check.call_name(c, arm, g)
                raw = answer(check.INITIAL)
                row = dict(id=key, requested="gpt-6.3-astra", effort="ultra", prompt="test",
                           prompt_sha256=check.sha(b"test"), raw=raw, answer_sha256=check.sha(raw.encode()),
                           input_tokens=2, output_tokens=3, total_tokens=5)
                receipts[key] = write(folder / "calls" / (key + ".json"), row)
    dispatch = dict(requested="gpt-6.3-astra", effort="ultra", timeout=360, sha=inputs, slots=list(receipts))
    plan = write(folder / "dispatch.json", dispatch)
    write(folder / "locked.json", dict(plan=plan, calls=receipts))
    write(folder / "results.json", {})
    assert len(check.sealed(folder)[1]) == 42
    write(folder / "calls/g1-c1-shared.json", {})
    with pytest.raises(ValueError, match="Modified receipt"):
        check.sealed(folder)
