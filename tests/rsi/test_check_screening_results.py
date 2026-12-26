"""Synthetic tests only. No reads of real trials, held-out rankings or calls."""
import csv
import io
import itertools
import json
import math

import pytest

from scripts.evidence_lab import check_screening_results as audit


@pytest.mark.parametrize("absent", ["locked.json", "results.json"])
def test_unfinished_directory_is_inaccessible(tmp_path, absent):
    for name in {"locked.json", "results.json"} - {absent}:
        (tmp_path / name).write_text("not valid JSON")
    with pytest.raises(ValueError, match=absent):
        audit.verify(tmp_path)


def proposal(plan):
    return {"raw": json.dumps(dict(hypothesis="x", rationale="y", falsifier="z", program=json.dumps(plan)))}


def test_invalid_and_transport_failures():
    assert audit.parse_call(proposal(audit.FOUNDER)) == (audit.FOUNDER, None)
    for invalid in ({"cut": True}, {"carry": -1}, {"high": [0] * 6}, {"low": [1]}, {"gate": 1001}):
        assert audit.parse_call(proposal(dict(audit.FOUNDER, **invalid))) == (None, "invalid_program")
    assert audit.parse_call({"raw": '{"x":0,"x":0}'}) == (None, "invalid_program")
    assert audit.parse_call({"error": "transport_exception"}) == (None, "transport_exception")


def test_thresholds_and_error_classification():
    old = dict(gate=1, audit=50, carry=50)
    assert audit.action(old, 0.0001, 0.03) == "reject"
    assert audit.action(old, 0.01, 0.0) == "rollback"
    assert audit.action(old, 0.01001, 0.0) == "accept"
    assert audit.verdict("accept", 0) == "tie"
    assert audit.verdict("rollback", 0.1) == "false_rollback"
    assert audit.verdict("reject", 0.1) == "false_reject"
    assert audit.verdict("accept", -0.1) == "false_accept"


class MatchedPool:
    name = "fake"
    family = "a"
    target = 10
    budget = 20
    pilot = 0

    def __init__(self, new_hits):
        self.new_hits = new_hits

    def hits(self, plan):
        if isinstance(plan, str):
            return 5
        return self.new_hits if plan["low"][1] else 5


def test_previous_rule_admits_and_failed_update_preserves_state():
    blocks = {"g1-gate": [MatchedPool(5)], "g1-audit": [MatchedPool(7)], "g1-feedback": [MatchedPool(8)]}
    candidate = dict(audit.policies()["lexical"], gate=-100, audit=-100)
    old = audit.rule(audit.FOUNDER)
    trial = audit.transition("feedback", 1, audit.FOUNDER, old, candidate, None, blocks)
    assert trial["event"] == "false_reject" and trial["active"] == audit.FOUNDER
    assert trial["next_rule"] == audit.rule(candidate)
    assert trial["controls"][1] == pytest.approx(.3)
    fixed = audit.transition("fixed", 1, audit.FOUNDER, old, candidate, None, blocks)
    assert fixed["next_rule"] == old
    failed = audit.transition("feedback", 2, trial["active"], trial["next_rule"], None, "bad", {})
    assert failed["active"] == audit.FOUNDER and failed["next_rule"] == trial["next_rule"]
    assert failed["action"] == "failed"


def test_seed_charge_tie_breaking_and_branch():
    works = [f"W{i:03d}" for i in range(100)]
    seed = min(works, key=lambda w: audit.sha(f"vf-seed-v1|fake|{w}".encode()))
    rest = [w for w in works if w != seed]
    positive = {seed, rest[0], rest[9], rest[-1]}
    raw = io.StringIO()
    writer = csv.writer(raw)
    writer.writerow(["work", "label", "initial", "bm25", *audit.FEATURES])
    for i, w in reversed(list(enumerate([seed, *rest]))):
        writer.writerow([w, int(w in positive), i, i, 0, int(w == rest[-1]), 0, 0, 0, 0])
    r = audit.Pool("fake", {"family": "a", "n": 100, "positives": 4}, raw.getvalue().encode())
    assert (r.pilot, r.budget, r.target) == (1, 20, 3)
    assert r.hits("static") == r.hits("bm25") == r.hits(audit.FOUNDER) == 2
    plan = dict(audit.FOUNDER, high=[0, 1, 0, 0, 0, 0])
    assert r.hits(plan) == 3
    assert r.hits(dict(plan, cut=2)) == 2


def test_direct_triplets_and_deletions():
    matrix = [[0, 1], [.75, .25], [.25, .75], [.5, .5]]
    panel = audit.enumerate_panel(matrix, audit.rule(audit.FOUNDER))
    for idx, value in enumerate(panel["regret"]):
        pool = [r for i, r in enumerate(matrix) if i != idx - 1]
        losses = []
        for sign in (-1, 1):
            changes = [sign * (y - x) for x, y in pool]
            for gate, audit_gain, evaluation in itertools.permutations(changes, 3):
                accept = min(gate, audit_gain) > 0
                losses.append(max(0, evaluation) - int(accept) * evaluation)
        assert value == pytest.approx(sum(losses) / len(losses))
    assert sum(panel["events"].values()) == sum(panel["actions"].values()) == 48
    assert audit.enumerate_panel(matrix, "reject")["regret"] == audit.enumerate_panel(matrix, "accept")["regret"]


def test_crossed_standard_errors_and_critical_values():
    assert audit.quantile(1) == pytest.approx(2.5705818356, abs=1e-9)
    assert audit.quantile(6) == pytest.approx(4.2193091159, abs=1e-9)
    data = [audit.deletes([(i + j) / 100 for j in range(6)]) for i in range(6)]
    estimate = audit.uncertainty(data, True)
    assert estimate["pp"] == pytest.approx(5)
    assert estimate["chain_se"] == pytest.approx(math.sqrt(3.5 / 6))
    assert estimate["family_se"] == pytest.approx(math.sqrt(3.5 / 6))
    assert estimate["se"] == pytest.approx(math.sqrt(7 / 6))
    assert estimate["simultaneous"][0] < estimate["ci95"][0]


def test_reports_reject_altered_counts_and_nonfinite_metrics():
    with pytest.raises(ValueError):
        audit.compare({"hits": 1}, {"hits": True})
    with pytest.raises(ValueError):
        audit.compare([1.0], [float("nan")])


def test_complete_synthetic_study_and_corruption(tmp_path):
    """All positives in the prefix give exact, known trajectories for every arm."""
    def write(path, value):
        raw = value.encode() if isinstance(value, str) else json.dumps(value).encode()
        (tmp_path / path).write_bytes(raw)
        return audit.sha(raw)

    def write_csv(name, rows):
        data = io.StringIO()
        writer = csv.DictWriter(data, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
        write(name, data.getvalue())

    (tmp_path / "rankings").mkdir()
    (tmp_path / "calls").mkdir()
    reviews, hashes = {}, {}
    groups = ["test"] * 6 + [f"g{g}-{phase}" for g in range(1, 5) for phase in audit.PHASES]
    for i, block in enumerate(groups):
        key = f"r{i:02d}"
        reviews[key] = dict(group=block, status="use", family=key, n=100, positives=4)
        works = [f"W{i:02d}{j:02d}" for j in range(100)]
        works.sort(key=lambda w: audit.sha(f"vf-seed-v1|{key}|{w}".encode()))
        lines = ["work,label,initial,bm25,seed,lexical,title,positive,contrast,bayes"]
        lines.extend(f"{w},{int(j < 4)},{j},{j},0,0,0,0,0,0" for j, w in enumerate(works))
        hashes[key] = write(f"rankings/{key}.csv", "\n".join(lines))
    files = {"PROTOCOL.md": write("PROTOCOL.md", "synthetic"),
             "corpus.json": write("corpus.json", {"reviews": reviews}),
             "rankings.json": write("rankings.json", hashes)}
    slots, calls, usage, decisions = {}, {}, [], []
    founder, rule = audit.FOUNDER, audit.rule(audit.FOUNDER)
    for arm, c in itertools.product(audit.ARMS, audit.CHAINS):
        previous = []
        for g in range(1, 5):
            name = audit.slot(c, arm, g)
            payload = dict(replicate=c, generation=g, active=founder, previous_rule=rule,
                           previous_trials=[] if arm == "masked" else previous)
            prompt = "test\n" + json.dumps(payload)
            raw = proposal(founder)["raw"]
            row = dict(id=name, requested="gpt-6.3-astra", effort="ultra", prompt=prompt, raw=raw,
                       prompt_sha256=audit.sha(prompt.encode()), answer_sha256=audit.sha(raw.encode()),
                       input_tokens=3, output_tokens=2, total_tokens=5)
            if name not in slots:
                slots[name] = write(f"calls/{name}.json", row)
                calls[name] = row
                usage.append({k: row.get(k) for k in audit.USAGE})
            item = dict(generation=g, parent=founder, rule=rule, proposal=founder, action="reject", event="tie")
            decisions.append(dict(item, chain=c, arm=arm, slot=name, error=None, active=founder,
                                  next_rule=rule, gains=dict.fromkeys(audit.PHASES, 0.0), controls=[0.0]*7))
            previous.append(dict(item, gains_bp=dict.fromkeys(audit.PHASES, 0.0), controls_bp=[0.0]*7))
    dispatch = write("dispatch.json", dict(files=files, order=list(slots), requested="gpt-6.3-astra",
                                           effort="ultra", timeout=360))
    write("locked.json", {"dispatch": dispatch, "calls": slots})
    write("decisions.json", decisions)
    write_csv("usage.csv", usage)
    histories = {(a, c): [dict(active=founder, proposal=founder, next_rule=rule)] * 4
                 for c in audit.CHAINS for a in audit.ARMS}
    pools = {}
    for name, info in reviews.items():
        pool = MatchedPool(3)
        pool.name = pool.family = name
        pool.pilot = pool.target = 3
        pool.hits = lambda p: 3
        pools.setdefault(info["group"], []).append(pool)
    summary, rows, panels, _ = audit.analyze(pools, histories)
    assert summary["total"] == summary["pilot"] == 18 and summary["budget"] == 120
    assert summary["selected"] == "seed" and summary["n"] == 6
    for kind, paths in summary["trajectories"].items():
        for path in paths.values():
            assert all(v["pp"] == (0 if kind == "regret" else 100) for v in path)
    assert all(v["pp"] == 0 for v in summary["contrasts"].values())
    assert len(summary["contrasts"]) == 55
    write("results.json", summary)
    write_csv("recall.csv", rows)
    write("panel.json", panels)
    answer = audit.verify(tmp_path)
    assert (answer["reported_tokens"], answer["physical_calls"], answer["decisions"]) == (300, 60, 72)
    assert answer["ordered_comparisons_per_rule"] == 5040
    assert answer["recall_rows"] == 1134
    assert answer["policy_panels"] == 92
    summary["total"] += 1
    write("results.json", summary)
    with pytest.raises(ValueError, match="results/total"):
        audit.verify(tmp_path)
    write("calls/g1-c1-shared.json", dict(calls["g1-c1-shared"], total_tokens=50))
    with pytest.raises(ValueError, match="Broken receipt"):
        audit.verify(tmp_path)
