"""Single exploratory comparison of both directions of each new search pair."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
import io
from itertools import permutations, product
import json
import os
from pathlib import Path

from . import score_decisions as score

exp, check, credit = score.exp, score.check, score.credit
TASKS = tuple(product("EF", exp.ENDPOINTS, exp.FOCUS))


def read(base, *, final=False):
    folder = base / "challenge"
    raw = (folder / "records.csv").read_bytes()
    meta = json.loads((folder / "provenance.json").read_bytes())
    check(exp.sha(raw) == meta["sha256"], "Sample digest")
    records = list(csv.DictReader(io.StringIO(raw.decode("utf8"))))
    identifiers = {r["id"] for r in records}
    check(len(records) == len(identifiers) == 3000 and all(identifiers), "Invalid panel size")
    for other in (base, base / "transfer"):
        with (other / "records.csv").open(encoding="utf8") as stream:
            check(not any(r["id"] in identifiers for r in csv.DictReader(stream)), "Repeated article")
    required = {(p, f, y) for p in "EF" for f in meta["panels"][p] for y in range(2021, 2026)}
    counts = Counter((r["panel"], r["field"], int(r["year"])) for r in records)
    check(len(required) == 30 and counts == dict.fromkeys(required, 100), "Incomplete evaluation group")
    data = {}
    for panel, endpoint in product("EF", exp.ENDPOINTS):
        rows = [exp.engine.Article(r["id"], int(r["year"]), r["field"], r["journal"], int(r["words"]),
                                   int(r["question"]), int(r["colon"]), int(r[endpoint]))
                for r in records if r["panel"] == panel and (final or int(r["year"]) < 2025)]
        check(all(r.words > 0 and r.journal and r.label in (0, 1) and r.question in (0, 1)
                  and r.colon in (0, 1) for r in rows), "Malformed article")
        data[panel, endpoint] = rows
    return data


def slot(t):
    return exp.runner.key(t) + "-1-probe"


def plan(base):
    folder = base / "challenge"
    info = exp.plan(base, True)
    for path in (folder / "PROTOCOL.md", folder / "records.csv", folder / "provenance.json", Path(__file__)):
        info["inputs"][path.name] = exp.sha(path.read_bytes().replace(b"\r\n", b"\n"))
    for name, parent in (("primary_lock", base), ("transfer_lock", base / "transfer")):
        info["inputs"][name] = exp.sha((parent / "locked.json").read_bytes())
    info["order"] = [slot(t) for t in TASKS]
    return info


def run(base, *, complete=None):
    folder = base / "challenge"
    calls = folder / "calls"
    dispatch, lock = folder / "dispatch.json", folder / "locked.json"
    settings = plan(base)
    if complete:
        calls.mkdir(exist_ok=True)
        if not dispatch.exists():
            exp.runner.save(dispatch, settings)
    else:
        check(lock.exists(), "Unsealed challenge")
    check(settings == json.loads(dispatch.read_bytes()), "Unexpected challenge settings")
    data = read(base)
    trials, receipts = {}, {}
    with ThreadPoolExecutor(max_workers=12 if complete else 1) as pool:
        futures = {t: pool.submit(exp.request, folder, slot(t), t, [], True, data[t[:2]], complete) for t in TASKS}
        for t in TASKS:
            r, h = futures[t].result()
            receipts[slot(t)] = r
            trials[t] = h
            if complete:
                print(slot(t), h["error"] or "probe", r.get("total_tokens"), flush=True)
    check(not any(calls.glob("*.pending")) and {p.stem for p in calls.glob("*.json")} == set(receipts),
          "Unexpected challenge receipts")
    manifest = dict(plan=exp.sha(dispatch.read_bytes()),
                    attempts={k: exp.sha((calls / (k+".json")).read_bytes()) for k in receipts})
    if complete and not lock.exists():
        exp.runner.save(lock, manifest)
    check(manifest == json.loads(lock.read_bytes()), "Modified challenge receipts")
    return trials, receipts


def compare(data, trials, states):
    """Keep both directions, retaining the threshold that belongs to each parent."""
    items, vectors = [], {}
    for panel, e in product("EF", exp.ENDPOINTS):
        task = panel + "-" + e
        rows = data[panel, e]
        alternatives = [exp.engine.FOUNDER]
        for d in exp.FOCUS:
            h = trials[panel, e, d]
            alternatives.append(exp.engine.FOUNDER if h["error"] else h["proposed"])
        for i, j in permutations(range(4), 2):
            name = f"{task}/{i}/{j}"
            trial = dict(parent=alternatives[i], proposed=alternatives[j], error=None, slot=name)
            h = exp.evaluate(trial, rows, credit.initial(), (2023, 2024, 2025))
            vectors[name] = score.components(rows, 2025, h)
            for d, path in states.items():
                actions = [score.score_decision(h, state) for state in path]
                for g, action in enumerate(actions):
                    items.append(dict(slot=name, task=task, parent=i, candidate=j, learner=d, generation=g,
                                      decision=action, frozen=actions[0], frozen_regret=score.regret(h, actions[0]),
                                      previous=actions[max(g-1, 0)], second=actions[2],
                                      mistake=credit.classify(action, h["feedback"]), regret=score.regret(h, action),
                                      **{s+"_gain": h[s]["gain"] for s in ("gate", "audit", "feedback")}))
    groups = {"all": items}
    for field in ("task", "learner"):
        for value in sorted({i[field] for i in items}):
            groups[f"{field}-{value}"] = [i for i in items if i[field] == value]
    for e in exp.ENDPOINTS:
        groups[e] = [i for i in items if i["task"].endswith("-" + e)]
    summary = []
    for group, values in groups.items():
        for g in range(5):
            selected = [r for r in values if r["generation"] == g]
            row = dict(section=group, generation=g, **score.describe(selected, vectors))
            for key in ("previous", "second"):
                v = score.paired(selected, vectors, key)
                row["vs_"+key], row["vs_"+key+"_se"] = v["reduction"], v["se"]
            summary.append(row)
    return items, summary


def tables(base=exp.BASE):
    trials, receipts = run(base)
    _, states, _ = exp.run(base)
    records, effects = compare(read(base, final=True), trials, states)
    usage = score.usage(receipts, [dict(slot=h["slot"], reason=h["error"] or "probe") for h in trials.values()])
    return {k: score.stats.as_csv(rows) for k, rows in
            (("decisions.csv", records), ("contrasts.csv", effects), ("usage.csv", usage))}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--directory", type=Path, default=exp.BASE)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--collect", action="store_true", help="Spend quota for this separate challenge only")
    mode.add_argument("--write", action="store_true")
    args = cli.parse_args()
    if args.collect:
        check(os.getenv("WEBUI_V2_MODE", "local").strip().lower() == "local" and
              os.getenv("VENUSFACTORY_RUNTIME_MODE", "local").strip().lower() == "local" and
              os.getenv("CODEX_APP_RUNTIME_CLI_PATH"), "Private desktop only")
        run(args.directory, complete=exp.runner.desktop.request)
    else:
        outputs = tables(args.directory)
        folder = args.directory / "challenge"
        if args.write:
            check(not any((folder / k).exists() for k in outputs), "Do not overwrite existing tables")
        for k, text in outputs.items():
            p = folder / k
            if args.write:
                with p.open("x", encoding="utf8", newline="\n") as stream:
                    stream.write(text)
            else:
                check(p.read_text(encoding="utf8") == text, "Changed challenge table " + k)
            print("verified", k)
