"""Independent, offline verification of the sealed E/F bidirectional challenge.

The only learned inputs come from independently replayed primary receipts.
No decision table, learned-state file or transfer outcome supplies a policy.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import io
from itertools import permutations, product
import json
import math
from pathlib import Path

if __package__:
    from . import check_transfer as tr
else:
    import check_transfer as tr

d = tr.d
check, loads, sha = d.check, d.loads, d.sha
SOURCE = Path(__file__).with_name("challenge.py")
TASKS = tuple(product("EF", d.FLAGS))
CALLS = tuple((*t, draw) for t in TASKS for draw in (1, 2, 3))
KEYS = ("task", "parent", "candidate", "learner", "generation")
METRICS = ("section", "generation", "valid", "accept", "reject", "rollback", "false_accept",
           "false_reject", "false_rollback", "tie", "correct", "regret", "reduction", "se",
           "changed", "switches", "helped", "hurt", "accuracy")


def archives(base):
    root = base / "challenge"
    check(all((p / "locked.json").is_file() for p in (base, base / "transfer", root)),
          "All three experiments must be locked")
    lock = loads((root / "locked.json").read_bytes())
    dispatch = (root / "dispatch.json").read_bytes()
    check(sha(dispatch) == lock["plan"], "Challenge dispatch digest")
    plan = loads(dispatch)
    names = [tr.slot(task) for task in CALLS]
    check(plan["order"] == names and set(lock["attempts"]) == set(names), "Challenge slot mismatch")
    check(plan["schedule"] == [[2023, 2024, 2025]] and plan["probes"] == 4, "Challenge design")
    check((plan["requested"], plan["effort"], plan["timeout"]) == (d.prior.MODEL, "ultra", 360),
          "Challenge model profile")
    bound = {"primary_lock": sha((base / "locked.json").read_bytes()),
             "transfer_lock": sha((base / "transfer/locked.json").read_bytes())}
    check(all(plan["inputs"][k] == v for k, v in bound.items()), "Prior lock mismatch")
    folder = root / "calls"
    check({p.stem for p in folder.glob("*.json")} == set(names) and not any(folder.glob("*.pending")),
          "Missing, extra or pending challenge call")
    probes = {}
    for name in names:
        raw = (folder / (name + ".json")).read_bytes()
        check(sha(raw) == lock["attempts"][name], f"{name}: receipt digest")
        probes[name] = loads(raw)
        d.receipt(name, probes[name])
    calls, primary, _, transfer = tr.archives(base)
    paths = [*d.CODE, SOURCE, root / "PROTOCOL.md",
             root / "records.csv", root / "provenance.json"]
    inputs = {p.name: p.read_bytes().replace(b"\r\n", b"\n") for p in paths}
    check(plan["inputs"] == {**bound, **{k: sha(v) for k, v in inputs.items()}}, "Challenge input change")
    return calls, primary, transfer, probes, inputs


def articles(inputs, excluded):
    raw, meta = inputs["records.csv"], loads(inputs["provenance.json"])
    check(sha(raw) == meta["sha256"], "Challenge sample mismatch")
    groups = {"E": [], "F": []}
    check(set(meta["panels"]) == set(groups) and len(set(meta["panels"]["E"] + meta["panels"]["F"])) == 6,
          "Expected six challenge queries")
    ids = set()
    for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        check(r["id"] not in excluded, "Challenge overlaps earlier sample")
        check(r["id"] and r["journal"] and r["id"] not in ids, "Missing or repeated article identifier")
        ids.add(r["id"])
        for k in ("words", "year", "colon", "question", *d.FLAGS):
            r[k] = int(r[k])
        check(r["words"] > 0 and all(r[k] in (0, 1) for k in ("colon", "question", *d.FLAGS)),
              "Invalid article measurements")
        check(r["panel"] in groups, "Unexpected panel")
        groups[r["panel"]].append(r)
    for key, rows in groups.items():
        required = dict.fromkeys(product(meta["panels"][key], range(2021, 2026)), 100)
        check(Counter((r["field"], r["year"]) for r in rows) == required, "Incomplete challenge strata")
    check(len(ids) == meta["rows"] == 3000, "Challenge sample count")
    return groups


def programs(probes, task, sample):
    specs = [d.exact.START]
    errors = Counter()
    max_error = 0
    for draw in (1, 2, 3):
        full = (*task, draw)
        row = probes[tr.slot(full)]
        max_error = max(max_error, tr.check_request(row, full, sample))
        spec, _, error = d.prior.decode(row)
        if spec == d.exact.START:
            error = "repeated_policy"
        if error:
            errors[error] += 1
        specs.append(d.exact.START if error else spec)
    return specs, errors, max_error


def replay(probes, data, states):
    scores = d.Replay(data)
    results, vectors, reasons = [], {}, Counter()
    max_error = 0
    check(set(states) == {1, 2, 3} and all(len(path) == 5 and path[0] == d.initial()
                                         for path in states.values()), "Expected three complete learner paths")
    for task in TASKS:
        sample = data[task[0]]
        policies, errors, err = programs(probes, task, sample)
        reasons.update(errors)
        max_error = max(max_error, err)
        losses = [scores.losses(task, spec) for spec in policies]
        for i, j in permutations(range(4), 2):
            key = (*task, i, j)
            parent, alternative = policies[i], policies[j]
            gate, audit, feedback = [scores.compare(task, y, parent, alternative) for y in (2023, 2024, 2025)]
            vectors[key] = {r["id"]: (r["journal"], losses[i][r["id"]] - losses[j][r["id"]])
                            for r in sample if r["year"] == 2025}
            for learner, trajectory in states.items():
                actions = [d.decide(state, parent, gate, audit) for state in trajectory]
                for g, action in enumerate(actions):
                    gain = feedback["gain"]
                    outcome = max(0.0, -gain if action == "accept" else gain)
                    baseline = max(0.0, -gain if actions[0] == "accept" else gain)
                    results.append(dict(task="-".join(task), parent=i, candidate=j, learner=learner, generation=g,
                                        decision=action, mistake=d.classify(action, feedback), gate_gain=gate["gain"],
                                        audit_gain=audit["gain"], feedback_gain=gain, regret=outcome,
                                        frozen=actions[0], frozen_regret=baseline, slot=key))
    check(len(vectors) == 48 and len(results) == 720, "Incomplete ordered pairs")
    return results, vectors, reasons, max_error


def aggregate(rows, vectors):
    for generation in range(5):
        items = [r for r in rows if r["generation"] == generation]
        check(len(items) == 144 and set(Counter(x["slot"] for x in items).values()) == {3},
              "Incorrect challenge weighting")
        actions = Counter(r["decision"] for r in items)
        labels = Counter(r["mistake"] for r in items)
        check(actions["failed"] == 0, "Fallback programs must still be scored")
        n = len(items) - labels["tie"]
        switches = [r for r in items if tr.indicator(r, "frozen")]
        improvements = [r["frozen_regret"] - r["regret"] for r in switches]
        _, _, reduction, se = tr.paired(items, vectors, "frozen")
        check(abs(math.fsum(improvements) / len(items) - reduction) <= d.TOL, "Regret direction mismatch")
        yield dict(section="all", generation=generation, valid=len(items),
                   **{key: actions[key] for key in ("accept", "reject", "rollback")},
                   **{key: labels[key] for key in ("false_accept", "false_reject", "false_rollback", "tie", "correct")},
                   regret=math.fsum(r["regret"] for r in items) / len(items), reduction=reduction, se=se,
                   changed=sum(r["decision"] != r["frozen"] for r in items), switches=len(switches),
                   helped=sum(x > d.TOL for x in improvements), hurt=sum(x < -d.TOL for x in improvements),
                   accuracy=labels["correct"] / n if n else None)


def check_pooled(path, rows):
    expected = {str(r["generation"]): r for r in rows}
    maximum = 0
    with path.open(encoding="utf-8-sig", newline="") as file:
        data = csv.DictReader(file)
        names = data.fieldnames or []
        check(set(METRICS) <= set(names) and len(names) == len(set(names)), "Pooled contrast columns")
        for row in data:
            if row["section"] != "all":
                continue
            g = row["generation"]
            check(g in expected, "Unknown or repeated generation")
            for key, want in expected.pop(g).items():
                value = row[key]
                if want is None:
                    check(value == "", f"G{g}: expected undefined {key}")
                elif key != "section":
                    maximum = max(maximum, d.prior.compare(want, float(value), f"G{g}/{key}"))
    check(not expected, "Missing pooled contrast")
    return maximum


def audit(base=d.BASE):
    base = Path(base)
    calls, primary, transfer, probes, challenge = archives(base)
    panels = d.panels(primary)
    ids = {r["id"] for sample in panels.values() for r in sample}
    previous = tr.articles(transfer, ids)
    ids.update(r["id"] for sample in previous.values() for r in sample)
    data = articles(challenge, ids)
    main, _, primary_error = d.replay(calls, panels)
    records, vectors, failures, probe_error = replay(probes, data, tr.checkpoints(main))
    contrasts = list(aggregate(records, vectors))
    path = base / "challenge"
    table = [{k: v for k, v in row.items() if k != "slot"} for row in records]
    errors = dict(primary_prompt=primary_error, challenge_prompt=probe_error,
                  decisions=tr.compare_csv(path / "decisions.csv", table, KEYS),
                  contrasts=check_pooled(path / "contrasts.csv", contrasts))
    return dict(ordered_pairs=len(vectors), decisions=len(records), pooled=contrasts,
                usage=d.usage(probes)["all"], substitutions=dict(failures),
                errors=errors, max_abs_error=max(errors.values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=d.BASE)
    print(json.dumps(audit(parser.parse_args().directory), sort_keys=True, indent=2, allow_nan=False))
