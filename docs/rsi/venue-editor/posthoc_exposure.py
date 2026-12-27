"""Post hoc, descriptive opportunity checks on the sealed development ledger only."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import scalar_editor as scalar


BASE = Path(__file__).resolve().parent
SEAL = "0e9ff4f18da7895f67ad2c32e12c35c397954f3974e30af9fa9eb975f580d401"
DEFAULT = dict(edit=["mul", 0.25, "d"], trial="a", keep=["add", "a", "b"])
ERROR = {"R": "false_refusal", "W": "false_withdrawal", "A": "false_acceptance"}
UNIT = 400000  # sum of four signed half-period gains in billionths per basis point


def _require(value, msg):
    if not value:
        raise ValueError(msg)


def _read(name, expected):
    path = BASE / name
    _require(path.is_file() and not path.is_symlink(), "missing or indirect input")
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    _require(sha256(raw).hexdigest() == expected, "unexpected development archive")
    return json.loads(raw)


def _vote(program, row):
    d = row["differences"]
    return "RWA"[scalar.decide(program, d[:2], d[2:4])]


def _gate(program):
    return program["trial"], program["keep"]


def _terminal(row, action):
    c = sum(row["differences"][4:])
    if not c:
        return "tie"
    return ERROR[action] if (c > 0) != (action == "A") else "none"


def _loss(row, action):
    d = row["differences"]
    b, c = sum(d[2:4]), sum(d[4:])
    return max(0, b, b+c) - {"R": 0, "W": b, "A": b+c}[action]


def _compare(pairs):
    """Each row contributes one paired comparison on exactly the same six gains."""
    actions = Counter()
    totals = Counter()
    losses = Counter()
    for row, alternative in pairs:
        actual = row["action"]
        actions[f"{alternative}_to_{actual}"] += 1
        for name, choice in (("comparison", alternative), ("real", actual)):
            losses[name] += _loss(row, choice)
            totals[name] += int(_terminal(row, choice) in ERROR.values())
        gains = _loss(row, alternative) - _loss(row, actual)
        losses["saved"] += max(gains, 0)
        losses["added"] += max(-gains, 0)
        totals["improved"] += int(gains > 0)
        totals["worsened"] += int(gains < 0)
        totals["changed"] += int(alternative != actual)
    n = sum(actions.values())
    net = losses["comparison"] - losses["real"]
    _require(net == losses["saved"] - losses["added"], "regret identity")
    return dict(valid=n, action_changed=totals["changed"], comparison_to_real=dict(actions),
                improved=totals["improved"], worsened=totals["worsened"],
                comparison_terminal_errors=totals["comparison"], real_terminal_errors=totals["real"],
                comparison_regret_sum_bp=losses["comparison"]/UNIT,
                real_regret_sum_bp=losses["real"]/UNIT,
                saved_bp=losses["saved"]/UNIT, added_bp=losses["added"]/UNIT,
                net_saved_bp=net/UNIT, mean_saved_bp=net/(UNIT*n) if n else None)


def _actions(rows):
    actions = Counter(row["action"] for row in rows)
    return {k: actions[k] for k in ("R", "W", "A", "failed")}


def _exposure(records):
    """One event is a real G vote. Check only the next submission and following vote."""
    shown = [r for r in records if r[3] is not None]
    offered = [r for r in shown if r[3]["child"] is not None]
    eligible = [r for r in shown if r[4] is not None]
    accepted = [r for r in eligible if r[3]["action"] == "A"]
    revised = [r for r in accepted if _gate(r[3]["installed"]) != _gate(r[3]["parent"])]
    tested = [r for r in revised if r[4]["child"] is not None]
    return dict(
        events=len(records), distinct_paths=len({r[0] for r in records}),
        by_generation={f"G{g}": sum(r[1] == g for r in records) for g in range(2, 6)},
        positive_regret=sum(_loss(r[2], r[2]["action"]) > 0 for r in records),
        regret_sum_bp=sum(_loss(r[2], r[2]["action"]) for r in records)/UNIT,
        no_later_prompt=len(records)-len(shown),
        plus1_feedback_prompts=len(shown), plus1_valid_offers=len(offered),
        plus1_offers_with_different_gate=sum(_gate(r[3]["child"]) != _gate(r[3]["parent"]) for r in offered),
        plus1_actions=_actions(r[3] for r in shown),
        plus1_not_installed=sum(r[3]["action"] != "A" for r in shown),
        plus2_round_exists=len(eligible), plus2_valid_offers=sum(r[4]["child"] is not None for r in eligible),
        plus1_actions_with_plus2_round=_actions(r[3] for r in eligible),
        plus1_revised_gate_installed_with_plus2_round=len(revised),
        plus2_revised_gate_paths=len({r[0] for r in tested}),
        plus2_revised_vs_previous=_compare((r[4], _vote(r[3]["parent"], r[4])) for r in tested),
    )


def _controls(pairs):
    valid = [r for r, _ in pairs if r["child"] is not None]
    same = [(r, f) for r, f in pairs if r["slot"] == f["slot"]]
    for r, f in same:
        _require(r["parent"] == f["parent"] and r["child"] == f["child"]
                 and r["differences"] == f["differences"], "shared offer on different inputs")
    return dict(
        attempts=len(pairs), real_actions=_actions(r for r, _ in pairs),
        real_refused_or_withdrawn=sum(r["action"] in ("R", "W") for r, _ in pairs),
        real_not_installed=sum(r["action"] != "A" for r, _ in pairs),
        real_regret_per_attempt_bp=sum(_loss(r, r["action"]) for r in valid)/(UNIT*len(pairs)),
        default_on_real=_compare((r, _vote(DEFAULT, r)) for r in valid),
        continuing_fixed=dict(
            actions=_actions(f for _, f in pairs),
            differing_requests=len(pairs)-len(same),
            different_parents=sum(r["parent"] != f["parent"] for r, f in pairs),
            different_installed=sum(r["installed"] != f["installed"] for r, f in pairs),
            differing_actions_including_failures=sum(r["action"] != f["action"] for r, f in pairs),
            different_parent_then_different_valid_offer=sum(
                r["parent"] != f["parent"] and r["child"] is not None and f["child"] is not None
                and r["child"] != f["child"] for r, f in pairs),
            regret_per_attempt_bp=sum(_loss(f, f["action"]) for _, f in pairs
                                      if f["child"] is not None)/(UNIT*len(pairs)),
            shared_request_only=_compare((r, f["action"]) for r, f in same if r["child"] is not None),
        ),
    )


def summary():
    seal = _read("sealed.json", SEAL)
    ledger = _read("ledger.json", seal["ledger.json"])
    history = ledger["history"]
    paths = range(1, 13)
    exposure = []
    rounds = {f"G{g}": [] for g in range(2, 6)}
    for p in paths:
        real, fixed = (history[f"{p}-{a}"] for a in ("real", "fixed"))
        _require(len(real) == len(fixed) == 5, "missing round")
        for i in range(1, 5):
            r, f = real[i], fixed[i]
            rounds[f"G{i+1}"].append((r, f))
            for line, row, judge in ((real, r, r["parent"]), (fixed, f, DEFAULT)):
                _require(line[i-1]["installed"] == row["parent"], "broken inheritance")
                if row["child"] is None:
                    _require(row["action"] == "failed", "missing failure")
                else:
                    _require(_vote(judge, row) == row["action"], "wrong gate")
                _require(row["installed"] == (row["child"] if row["action"] == "A" else row["parent"]),
                         "unmatched installed program")
            if r["child"] is None:
                continue
            following = real[i+1] if i < 4 else None
            later = real[i+2] if i < 3 else None
            if following:
                name = "calls/" + following["slot"] + ".json"
                text = _read(name, seal[name])["prompt"]
                body = json.loads(text[text.rindex('{"incumbent":'):])
                last = body["previous"][-1]
                _require((body["path"], body["round"], last["g"]) == (p, i+2, i+1)
                         and last["outer"]["candidate"] == r["child"]
                         and last["outer"]["audit"]["error"] == _terminal(r, r["action"])
                         and last["outer"]["audit"]["regret"] == _loss(r, r["action"])/UNIT,
                         "missing feedback in next request")
            exposure.append((p, i+1, r, following, later))
    groups = {key: _exposure([r for r in exposure if _terminal(r[2], r[2]["action"]) == key])
              for key in (*ERROR.values(), "none", "tie")}
    return dict(
        analysis="Post hoc descriptive analysis of sealed development decisions only",
        seal_sha256=SEAL,
        interpretation=[
            "G excludes initialization. plus1 and plus2 denote G+1 and G+2 following each real vote.",
            "R refuses, W withdraws and A retains. Failed deliveries keep the incumbent without a vote.",
            "G+1 sees the G audit. Its proposed gate can first vote at G+2 if installed.",
            "The revised gate must differ syntactically in trial or keep. This need not change an action.",
            "Repeated events share paths and development inputs. They are not independent.",
            "Same-input substitutions freeze the observed six values. They do not simulate new lineages.",
            "Positive net savings favor real. One basis point is 0.0001 Brier loss.",
            "Each valid pair contributes once to sums. Per-attempt rates assign zero to failed deliveries.",
            "A terminal sign error can have zero regret. Neither exposure nor a changed vote identifies causality.",
        ],
        by_terminal_feedback=groups,
        by_round={key: _controls(pairs) for key, pairs in rounds.items()},
        pooled=_controls([pair for batch in rounds.values() for pair in batch]),
    )


if __name__ == "__main__":
    print(json.dumps(summary(), indent=2, sort_keys=True, allow_nan=False))
