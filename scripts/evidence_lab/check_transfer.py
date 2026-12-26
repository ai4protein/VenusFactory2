"""Independent replay of the locked decision-transfer experiment.

Read only locked inputs, reconstruct four primary state updates from scratch,
then verify the transfer decisions and paired effects without model calls.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import product
import csv
import io
import json
import math
from pathlib import Path

if __package__:
    from . import check_decisions as d
else:
    import check_decisions as d

check, loads, sha, exact = d.check, d.loads, d.sha, d.exact
TASKS = tuple(product("CD", d.FLAGS, (1, 2, 3)))


def slot(task):
    return "-".join(map(str, (*task, 1, "probe")))


def archives(base):
    folder = base / "transfer"
    check(all((p / "locked.json").is_file() for p in (base, folder)), "Both experiments must be locked")
    lock = loads((folder / "locked.json").read_bytes())
    dispatch = (folder / "dispatch.json").read_bytes()
    check(lock["plan"] == sha(dispatch), "Transfer dispatch digest")
    plan = loads(dispatch)
    names = [slot(task) for task in TASKS]
    check(plan["order"] == names and set(lock["attempts"]) == set(names), "Transfer slot mismatch")
    check(plan["schedule"] == [[2023, 2024, 2025]] and plan["probes"] == 4, "Transfer schedule")
    check((plan["requested"], plan["effort"], plan["timeout"]) == (d.prior.MODEL, "ultra", 360),
          "Transfer model profile")
    root = folder / "calls"
    check({f.stem for f in root.glob("*.json")} == set(names) and not any(root.glob("*.pending")),
          "Unexpected transfer receipts")
    probes = {}
    for name in names:
        content = (root / (name + ".json")).read_bytes()
        check(sha(content) == lock["attempts"][name], f"{name}: transfer receipt digest")
        probes[name] = loads(content)
        d.receipt(name, probes[name])
    calls, primary = d.locked_inputs(base)
    paths = d.CODE + [base / "PROTOCOL.md", folder / "records.csv", folder / "provenance.json"]
    transfer = {p.name: p.read_bytes().replace(b"\r\n", b"\n") for p in paths}
    check({p: sha(raw) for p, raw in transfer.items()} == plan["inputs"], "Transfer input digest")
    return calls, primary, probes, transfer


def articles(inputs, excluded):
    raw, meta = inputs["records.csv"], loads(inputs["provenance.json"])
    check(sha(raw) == meta["sha256"], "Transfer provenance digest")
    groups, ids = {"C": [], "D": []}, set()
    check(set(meta["panels"]) == set(groups) and len(set(meta["panels"]["C"] + meta["panels"]["D"])) == 6,
          "Unexpected transfer panels")
    for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        check(row["id"] not in excluded, "Primary and transfer samples overlap")
        check(row["id"] and row["id"] not in ids and row["journal"], "Invalid article identity")
        ids.add(row["id"])
        for key in ("words", "year", "question", "colon", *d.FLAGS):
            row[key] = int(row[key])
        check(row["words"] > 0 and all(row[k] in {0, 1} for k in ("question", "colon", *d.FLAGS)),
              "Invalid article row")
        check(row["panel"] in groups, "Unexpected panel")
        groups[row["panel"]].append(row)
    for label, sample in groups.items():
        expected = dict.fromkeys(product(meta["panels"][label], range(2021, 2026)), 100)
        check(Counter((r["field"], r["year"]) for r in sample) == expected, "Incomplete transfer quota")
    check(len(ids) == meta["rows"] == 3000, "Transfer sample size")
    return groups


def checkpoints(main):
    states = {}
    for draw in (1, 2, 3):
        path = [d.initial()]
        for g in range(1, 5):
            arm = "shared" if g == 1 else "learning"
            trials = [main[f"{p}-{e}-{draw}-{g}-{arm}"] for p, e in product("AB", d.FLAGS)]
            after = trials[0]["state_after"]
            check(all(t["state_before"] == path[-1] and t["state_after"] == after for t in trials),
                  "Broken primary batch")
            path.append(after)
        states[draw] = path
    return states


def check_request(row, task, sample):
    _, endpoint, draw = task
    prefix, split, data = row["prompt"].partition("\nEvidence:\n")
    check(split and sha((prefix + split).encode()) == d.PREFIX, f"{row['id']}: transfer instructions")
    expected = dict(flag_at_retrieval=d.FLAGS[endpoint], generation=1, emphasis=d.FOCUS[draw],
                    active=exact.START, past_trials=[],
                    summary=d.prior.profile([r for r in sample if r["year"] < 2023], endpoint))
    return d.prior.compare(expected, loads(data), row["id"] + "/transfer")


def replay(probes, data, states):
    """Use the identical proposal and year-specific paired losses under each checkpoint."""
    score = d.Replay(data)
    rows, vectors = [], {}
    prompt_error = 0
    for task in TASKS:
        panel, endpoint, draw = task
        name = slot(task)
        prompt_error = max(prompt_error, check_request(probes[name], task, data[panel]))
        policy, _, error = d.prior.decode(probes[name])
        if policy == exact.START:
            error = "repeated_policy"
        candidate = exact.START if error else policy
        fields = dict(slot=name, task=f"{panel}-{endpoint}", draw=draw, arm="probe")
        evidence = {}
        for stage, year in zip(("gate", "audit", "feedback"), (2023, 2024, 2025)):
            result = score.compare(task, year, exact.START, candidate)
            evidence[stage] = result
            fields[stage + "_year"] = year
            for k in ("gain", "se", "previous", "selected"):
                fields[stage + "_" + k] = result[k]
        reference, proposal = (score.losses(task, p) for p in (exact.START, candidate))
        vectors[name] = {r["id"]: (r["journal"], reference[r["id"]] - proposal[r["id"]])
                         for r in data[panel] if r["year"] == 2025}
        gain = fields["feedback_gain"]
        for draw_id in (1, 2, 3):
            path = states[draw_id]
            check(len(path) == 5 and path[0] == d.initial(), "Unexpected learner checkpoints")
            choices = ["failed" if error else d.decide(state, exact.START, evidence["gate"], evidence["audit"])
                       for state in path]

            def regret(action):
                return max(0, -gain if action == "accept" else gain)

            for g, action in enumerate(choices):
                rows.append(dict(**fields, generation=g, learner=draw_id, decision=action,
                                 mistake=d.classify(action, evidence["feedback"]), reason=error or action,
                                 frozen=choices[0], previous=choices[max(0, g - 1)], second=choices[2],
                                 regret=regret(action), frozen_regret=regret(choices[0])))
    return rows, vectors, prompt_error


def indicator(row, comparator):
    return int(row["decision"] == "accept") - int(row[comparator] == "accept")


def paired(valid, vectors, comparator):
    """Keep all valid opportunities in the denominator, including unchanged decisions.

    Aggregate repeated contributions within each article, then center each
    journal by its actual exposure count. This also handles missing proposals.
    """
    if not valid:
        return 0, 0, None, None
    copies = Counter(r["slot"] for r in valid)
    weights = Counter()
    for r in valid:
        weights[r["slot"]] += indicator(r, comparator)
    check(len({len(vectors[key]) for key in copies}) == 1, "Unequal samples per opportunity")
    articles, journals, counts = defaultdict(Fraction), {}, Counter()
    for key, count in copies.items():
        for uid, (journal, delta) in vectors[key].items():
            check(journals.setdefault(uid, journal) == journal, "Journal disagreement")
            articles[uid] += delta * weights[key]
            counts[journal] += count
    totals = defaultdict(Fraction)
    for uid, delta in articles.items():
        totals[journals[uid]] += delta
    n, k = sum(counts.values()), len(counts)
    check(k > 1, "Insufficient journals")
    mean = sum(totals.values()) / n
    variance = sum((total - counts[j] * mean)**2 for j, total in totals.items()) * k / ((k - 1) * n**2)
    return len(articles), k, float(mean), math.sqrt(variance)


def contrasts(records, vectors):
    groups = defaultdict(list)
    for row in records:
        g = row["generation"]
        groups["all", g].append(row)
        for key in ("task", "learner", "draw"):
            groups[f"{key}-{row[key]}", g].append(row)
    for (section, g), subset in groups.items():
        valid = [r for r in subset if r["decision"] != "failed"]
        counts = Counter(r["decision"] for r in subset)
        labels = Counter(r["mistake"] for r in subset)
        n = len(valid) - labels["tie"]
        changes = [indicator(r, "frozen") * r["feedback_gain"] for r in valid]
        articles, journals, reduction, se = paired(valid, vectors, "frozen")
        regret = math.fsum(r["regret"] for r in valid) / len(valid) if valid else None
        if valid:
            baseline = math.fsum(r["frozen_regret"] for r in valid) / len(valid)
            check(abs(baseline - regret - reduction) <= d.TOL, "Regret and paired loss differ")
        result = dict(section=section, generation=g, proposals=len({r["slot"] for r in subset}),
                      opportunities=len(subset), valid=len(valid), failed=counts["failed"],
                      accuracy=labels["correct"] / n if n else None, regret=regret,
                      changed=sum(r["decision"] != r["frozen"] for r in valid),
                      switches=sum(bool(indicator(r, "frozen")) for r in valid),
                      helped=sum(x > d.TOL for x in changes), hurt=sum(x < -d.TOL for x in changes),
                      articles=articles, journals=journals, reduction=reduction, se=se)
        result.update({k: counts[k] for k in ("accept", "rollback", "reject")})
        result.update({k: labels[k] for k in ("correct", "tie", "false_accept", "false_reject", "false_rollback")})
        for key in ("previous", "second"):
            value, uncertainty = (None, None) if key == "second" and g < 2 else paired(valid, vectors, key)[2:]
            result["vs_" + key], result["vs_" + key + "_se"] = value, uncertainty
        yield result


def compare_csv(path, expected, keys):
    def index(row):
        return tuple(str(row[k]) for k in keys)

    lookup = {index(r): r for r in expected}
    check(len(lookup) == len(expected), "Duplicate replay keys")
    maximum = 0
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames or []
        check(len(fields) == len(set(fields)) and set(expected[0]) <= set(fields), f"{path.name}: missing columns")
        for row in reader:
            key = index(row)
            check(key in lookup, f"{path.name}: unexpected or repeated {key}")
            for field, target in lookup.pop(key).items():
                text = row[field]
                where = f"{path.name}/{key}/{field}"
                if target is None:
                    check(text == "", f"{where}: should be empty")
                else:
                    value = float(text) if type(target) in (int, float) else text
                    maximum = max(maximum, d.prior.compare(target, value, where))
    check(not lookup, f"{path.name}: missing records")
    return maximum


def audit(base=d.BASE):
    base = Path(base)
    calls, primary, probes, transfer = archives(base)
    panels = d.panels(primary)
    sample = articles(transfer, {r["id"] for rows in panels.values() for r in rows})
    main, _, main_error = d.replay(calls, panels)
    records, vectors, prompt_error = replay(probes, sample, checkpoints(main))
    summary = list(contrasts(records, vectors))
    check(len(records) == 180 and len(summary) == 55, "Unexpected transfer design")
    folder = base / "transfer"
    errors = dict(primary_prompt=main_error, transfer_prompt=prompt_error,
                  decisions=compare_csv(folder / "decisions.csv", records, ("slot", "learner", "generation")),
                  contrasts=compare_csv(folder / "contrasts.csv", summary, ("section", "generation")))
    return {"primary_receipts": len(calls), "transfer_receipts": len(probes),
            "transfer_usage": d.usage(probes)["all"], "decision_rows": len(records), "contrast_rows": len(summary),
            "max_abs_error": max(errors.values()), "errors": errors,
            "pooled": [row for row in summary if row["section"] == "all"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=d.BASE)
    print(json.dumps(audit(parser.parse_args().directory), sort_keys=True, indent=2, allow_nan=False))
