"""Offline synthetic checks of prompt attribution, delivery and wave barriers."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json

import pytest

from scripts.evidence_lab import check_sibling_binding as audit


SEED = "ce"*32
RULE = {"trial": [20, 1, 0, 0, 0, 0], "keep": [20, 1, 1, 0, 0, 0, 0]}
MISSING = [False]*3 + [True]*45
# Two refusals with different B signs, one withdrawal, then archived failures.
PACKET = [[0, 0, 0, 7200, 0, 14400, 0], [0, -1, 0, -14400, 0, -7200, 0],
          [1, 0, 0, -7200, 0, 7200, 0]] + [[0]*7]*45


def expected_table(swapped):
    lines = [f"{a}{i:03b} 000 000 +00000 +00000 +00000" for a in "RWA" for i in range(8)]
    if swapped:
        lines[0] = "R000 008 008 -00002 +00002 -00002"
        lines[1] = "R001 008 000 +00001 -00001 +00000"
    else:
        lines[0] = "R000 008 000 -00002 -00001 -00002"
        lines[1] = "R001 008 008 +00001 +00002 +00003"
    lines[12] = "W100 008 008 -00001 +00001 +00001"
    return "\n".join(lines)


def test_terminal_pair_moves_and_rounded_display():
    for swap in (False, True):
        text, counts = audit._feedback(RULE, [PACKET]*8, MISSING, SEED, 1, 2, swap)
        assert text == expected_table(swap)
        assert counts == dict.fromkeys(("moved", "changed", "sum_changed", "sign_changed",
                                        "cross_bin", "error_changed"), 16*swap) | {
                                            "visible_cells": 2*swap}
    cells = [[1, 0, -3600, 10800, -18000]] + [[0]*5]*23
    assert audit._format(cells)[0] == "R000 001 000 +00000 +00002 -00002"


def test_invisible_moves_do_not_count_as_new_prompts():
    same = [PACKET[0], PACKET[0], *PACKET[2:]]
    text, info = audit._feedback(RULE, [same]*8, MISSING, SEED, 1, 2, True)
    original, _ = audit._feedback(RULE, [same]*8, MISSING, SEED, 1, 2, False)
    assert text == original
    assert (info["moved"], info["changed"], info["visible_cells"]) == (16, 0, 0)


def answer(program):
    return json.dumps(dict(hypothesis="x", rationale="y", falsifier="z", program=json.dumps(program)))


def test_response_schema():
    assert audit._decode(answer(RULE)) == RULE
    assert audit._decode(answer(RULE | {"trial": [1, 1, 1, 1, -1, 1]})) is None
    assert audit._decode('{"hypothesis":"duplicate",'+answer(RULE)[1:]) is None
    assert audit._decode("not json") is None


def digest(text):
    return sha256(text.encode()).hexdigest()


def receipt(slot, prompt, generation, index, serial):
    start = datetime(2025, 1, 1, generation, index//6, tzinfo=timezone.utc)
    row = dict(id=slot, prompt=prompt, prompt_sha256=digest(prompt), requested="gpt-6.3-astra",
               effort="ultra", started=start.isoformat(), seconds=1.0,
               finished=(start+timedelta(seconds=1)).isoformat())
    error = {1: "timeout", 15: "invalid_program"}.get(serial)
    if error == "timeout":
        row.update(raw=None, error=error)
    else:
        body = "{}" if error else answer(RULE)
        row.update(raw=body, answer_sha256=digest(body), exit=0, input_tokens=55,
                   output_tokens=5, cached_input_tokens=17, reasoning_output_tokens=2,
                   total_tokens=60)
    usage = {k: row.get(k) for k in ("version", "actual_model", "seconds", "cost_usd",
             "reconnections", "https_retry", "exit", "input_tokens", "output_tokens",
             "total_tokens", "cached_input_tokens", "reasoning_output_tokens")}
    return row, dict(usage, error=error)


@pytest.fixture
def sample():
    data = {p: [[PACKET]*8]*5 for p in range(1, 13)}
    histories = {f"{p}-{arm}": [] for p in data for arm in ("true", "sham", "local")}
    ledger = dict(histories=histories, order=[], usage={})
    calls = {}
    head = audit._instruction()
    for g in range(1, 6):
        owners = {}
        for key in sorted(histories, key=lambda k: digest(f"call|{SEED}|{g}|"+k.replace("-", "|"))):
            path, arm = key.split("-")
            p = int(path)
            swapped = g > 1 and arm != "true"
            # Only a path and a visible swap can distinguish these synthetic prompts.
            if (p, swapped) not in owners:
                slot = owners[p, swapped] = f"g{g}-p{p:02}-{arm}"
                params = dict(current=RULE, generation=g, path=p)
                text = head + json.dumps(params, sort_keys=True, separators=(",", ":")) + "\n"
                if g > 1:
                    text += expected_table(swapped)
                calls[slot], ledger["usage"][slot] = receipt(slot, text, g, len(owners)-1, len(calls)+1)
            slot = owners[p, swapped]
            error = ledger["usage"][slot]["error"]
            histories[key].append(dict(slot=slot, parent=RULE, retained=RULE, error=error,
                                       binding=dict(moved=16*swapped, changed=16*swapped),
                                       proposal=None if error else RULE,
                                       action="failed" if error else "initial" if g == 1 else "R"))
        ledger["order"].append(list(owners.values()))
    return ledger, data, lambda _: MISSING, SEED, calls


def test_complete_schedule(sample):
    report = audit.verify(*sample)
    assert report["physical"]["slots"] == 108
    assert report["logical"]["slots"] == 180
    assert report["reused"] == 72
    assert report["physical"]["failed"] == 2
    assert report["physical"]["known"]["total_tokens"] == 107*60
    assert report["physical"]["missing"]["total_tokens"] == 1
    assert report["timing"]["consistent"]
    assert report["timing"]["waves"] == [2, 4, 4, 4, 4]
    assert [x["true_local_different"] for x in report["generations"]] == [0, 12, 12, 12, 12]
    assert report["exposure_checks"] == dict(valid=True, final_prompts=True, descendants=False)
    json.dumps(report, allow_nan=False)


@pytest.mark.parametrize(("field", "reason"), [
    ("usage", "usage"), ("prompt", "g2-.* prompt"), ("answer", "answer hash"),
    ("slot", "1-sham G1 assignment"), ("binding", "4-local G2 assignment"),
    ("order", "physical request order"), ("extra", "physical receipt coverage"),
])
def test_reject_corruption(sample, field, reason):
    ledger, _, _, _, calls = sample
    row = calls[ledger["order"][1][1]]
    if field == "usage":
        row["input_tokens"] += 1
    elif field == "prompt":
        row["prompt_sha256"] = "stale"
    elif field == "answer":
        row["raw"] = "{}"
    elif field == "slot":
        ledger["histories"]["1-sham"][0]["slot"] = "invalid"
    elif field == "binding":
        ledger["histories"]["4-local"][1]["binding"]["changed"] = 0
    elif field == "order":
        ledger["order"][0].reverse()
    else:
        calls["extra"] = row
    with pytest.raises(ValueError, match=reason):
        audit.verify(*sample)


def test_suspect_clocks_keep_structural_verdict(sample):
    ledger, _, _, _, calls = sample
    order = ledger["order"]
    calls[order[1][0]]["started"] = "2024-12-31T11:00:00Z"
    calls[order[1][9]]["finished"] = "2024-12-31T10:00:00Z"
    calls[order[2][0]]["finished"] = "2025-01-01T03:35:00Z"
    report = audit.verify(*sample)
    assert report["bindings_verified"] and not report["timing"]["consistent"]
    assert {x["kind"] for x in report["timing"]["uncertain"]} == {
        "clock_difference", "generation_overlap", "wave_overlap"}
