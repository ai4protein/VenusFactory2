"""Paired desktop trials on development families. Test scores remain sealed here."""
from __future__ import annotations

import argparse
from collections import defaultdict
import concurrent.futures as cf
import json
import os
from pathlib import Path

from . import run_feedback as runner
from . import screen_corpus as corpus
from agent.scientist.evidence_lab import screening as sc

BASE = corpus.BASE
CHAINS = range(1, 7)
RULE = {k: sc.BASE[k] for k in ("gate", "audit", "carry")}


def jobs(gen):
    for chain in CHAINS:
        offset = (chain + gen) % 3
        arms = sc.ARMS[offset:] + sc.ARMS[:offset]
        for arm in (("shared",) if gen == 1 else arms):
            yield chain, arm, f"g{gen}-c{chain}-{arm}"


def plan(base):
    sources = [Path(__file__), Path(sc.__file__), Path(runner.__file__), Path(runner.desktop.__file__),
               Path(corpus.__file__), Path(corpus.__file__).with_name("screen_partition.py"),
               Path(corpus.__file__).with_name("screen_scores.py"), base / "PROTOCOL.md",
               base / "corpus.json", base / "rankings.json"]
    return dict(files={p.name: runner.sha(p.read_bytes().replace(b"\r\n", b"\n")) for p in sources},
                order=[n for g in range(1, 5) for _, _, n in jobs(g)],
                requested="gpt-6.3-astra", effort="ultra", timeout=360)


def load(base, *, test=False):
    groups = defaultdict(list)
    reviews = json.loads((base / "corpus.json").read_bytes())["reviews"]
    hashes = json.loads((base / "rankings.json").read_bytes())
    runner.check(set(hashes) == {k for k, v in reviews.items() if v["status"] == "use"}, "Missing rankings")
    for name, hash_value in sorted(hashes.items()):
        info = reviews[name]
        path = base / "rankings" / (name + ".csv")
        runner.check(corpus.digest(path) == hash_value, "Changed scores " + name)
        if (info["group"] == "test") == test:
            groups[info["group"]].append(sc.Review.read(path, info))
    return dict(groups)


def current(history):
    return (history[-1]["active"], history[-1]["next_rule"]) if history else (sc.BASE, RULE)


def summarize(item):
    public = {k: item[k] for k in ("generation", "parent", "rule", "proposal", "action", "event")}
    if item["proposal"]:
        public["gains_bp"] = {k: round(v * 10000, 3) for k, v in item["gains"].items()}
        public["controls_bp"] = [round(v * 10000, 3) for v in item["controls"]]
    return public


def prompt(history, arm, chain):
    parent, rule = current(history)
    info = dict(replicate=chain, generation=len(history)+1, active=parent, previous_rule=rule,
                previous_trials=[] if arm == "masked" else list(map(summarize, history)))
    return """Scientist. Study only bibliographic ranking. No tools, code, citations or interventions.
Propose one falsifiable update. Maximize family-average recall on new review topics at a fixed
reading budget. A known included seed counts against the budget but is excluded from recall.
All rankers first screen 10% by seed cosine, then select the next 10% by weighted midrank sum.
The six ranks, all higher better, are seed text TF-IDF cosine, seed BM25, title cosine, positive
centroid cosine, positive minus negative centroid cosine, length-normalized multinomial Bayes.
Use weights high if at least cut additional inclusions appeared in the first 10%, else low.
Return only four strings hypothesis, rationale, falsifier (one short sentence each), and program.
program must itself be a JSON string encoding precisely six keys, with integers only:
{"cut":1,"low":[1,0,0,0,0,0],"high":[1,0,0,0,0,0],"gate":0,"audit":0,"carry":0}
Each weight 0..100, each vector nonzero, cut 1..100, gate and audit -1000..1000, carry 0..100.
Also improve the upgrade decision for future rounds. Existing rule evaluates this proposal:
reject when gate gain <= gate threshold. Otherwise retain only if the carry percent blend of
gate gain and (100-carry) percent audit gain exceeds audit threshold, else roll back.
All gains in basis points (100 = one percentage point), proposed minus current recall.
Gate, audit and subsequent feedback each use different fresh families. A false accept hurt
on feedback. A false reject or false rollback missed an improvement. Controls report on
feedback the six single ranks then equal weights relative to the active ranker before the change.
Use available feedback to adjust weights and thresholds. Keep decisions cautious about transfer.
No access to future labels. Only previous_rule governs admission, ignore thresholds in active.
""" + json.dumps(info, sort_keys=True, separators=(",", ":"))


def attempt(folder, slot, question, complete):
    path = folder / (slot + ".json")
    if path.with_suffix(".pending").exists():
        raise ValueError("Ambiguous pending call " + slot)
    if path.exists():
        row = json.loads(path.read_bytes())
    elif complete is not None:
        row = runner.invoke(path, slot, question, complete)
    else:
        raise FileNotFoundError(slot)
    runner.check(row["id"] == slot and row["prompt"] == question
                 and row["prompt_sha256"] == runner.sha(question.encode()), "Prompt mismatch")
    runner.check(row["requested"] == "gpt-6.3-astra" and row["effort"] == "ultra", "Profile mismatch")
    if isinstance(row.get("raw"), str):
        runner.check(row["answer_sha256"] == runner.sha(row["raw"].encode()), "Answer mismatch")
    if row.get("total_tokens") is not None:
        runner.check(row["total_tokens"] == row["input_tokens"] + row["output_tokens"], "Usage mismatch")
    if row.get("error"):
        return row, None, row["error"]
    try:
        return row, sc.parse(row.get("raw")), None
    except (ValueError, TypeError, RecursionError):
        return row, None, "invalid_program"


def run(base=BASE, *, complete=None, workers=1):
    calls = base / "calls"
    dispatch = base / "dispatch.json"
    blueprint = plan(base)
    if complete:
        calls.mkdir(exist_ok=True)
        if not dispatch.exists():
            runner.save(dispatch, blueprint)
    runner.check(json.loads(dispatch.read_bytes()) == blueprint, "Protocol changed")
    blocks = load(base)
    histories = {(c, arm): [] for c in CHAINS for arm in sc.ARMS}
    receipts = {}
    for gen in range(1, 5):
        with cf.ThreadPoolExecutor(max_workers=workers) as pool:
            jobs_by_id = {}
            for c, arm, name in jobs(gen):
                history = [] if gen == 1 else histories[c, arm]
                q = prompt(history, arm, c)
                jobs_by_id[pool.submit(attempt, calls, name, q, complete)] = c, arm, name
            for future in cf.as_completed(jobs_by_id):
                c, arm, name = jobs_by_id[future]
                row, proposal, error = future.result()
                receipts[name] = row
                for target in (sc.ARMS if gen == 1 else (arm,)):
                    h = histories[c, target]
                    item = sc.advance(blocks, gen, *current(h), proposal, error, target)
                    h.append(dict(item, slot=name))
                if complete:
                    print(name, error or item["action"], row.get("total_tokens"), flush=True)
        if complete and all(h[-1]["error"] for h in histories.values()):
            raise RuntimeError("Entire generation failed. Preserve the attempts and inspect transport.")
    runner.check(set(receipts) == {p.stem for p in calls.glob("*.json")} and not list(calls.glob("*.pending")),
                 "Unexpected attempts")
    lock = dict(dispatch=corpus.digest(dispatch), calls={
        name: corpus.digest(calls / (name + ".json")) for name in sorted(receipts)})
    path = base / "locked.json"
    if complete and not path.exists():
        runner.save(path, lock)
    runner.check(json.loads(path.read_bytes()) == lock, "Trial records changed")
    print(len(receipts), "requests", sum(r.get("total_tokens") or 0 for r in receipts.values()), "known tokens",
          sum(r.get("total_tokens") is None for r in receipts.values()), "unknown")
    return histories, receipts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", action="store_true")
    parser.add_argument("--workers", type=int, choices=range(1, 19), default=1)
    args = parser.parse_args()
    if args.collect:
        runner.check(all(os.getenv(k, "local").strip().lower() == "local"
                         for k in ("WEBUI_V2_MODE", "VENUSFACTORY_RUNTIME_MODE"))
                     and os.getenv("CODEX_APP_RUNTIME_CLI_PATH"), "Local desktop required")
    run(complete=runner.desktop.request if args.collect else None, workers=args.workers)
