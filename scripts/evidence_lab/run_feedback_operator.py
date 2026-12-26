"""Local acquisition with one shared operator per path and generation."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path

from scripts.evidence_lab import operator_episodes as episodes, run_direct_review as previous
from agent.scientist.evidence_lab import feedback_operator as policy

ROOT = previous.ROOT
BASE = previous.BASE.parent/"feedback-operator"
PATHS = range(1, 13)
ROUNDS = range(1, 6)
read, digest, check, verify = previous.read, previous.digest, previous.check, previous.verify
runner = previous.runner


def inputs():
    files = [Path(p.__file__) for p in (policy, episodes, runner, runner.desktop, previous)]
    files.extend([Path(__file__), BASE/"PROTOCOL.md", Path(runner.desktop.__file__).with_name("accounting.py"),
                  Path(policy.__file__).with_name("feedback_attribution.py")])
    files.extend(BASE.parent/key/"panel.json" for key in ("direct-review","trial-learning","generator-inheritance"))
    return {f.relative_to(ROOT).as_posix(): digest(f) for f in files}


def physical(folder, slot, prompt, complete):
    target = folder/(slot+".json")
    if not target.exists():
        check(complete is not None, "Missing response "+slot)
        row = runner.invoke(target, slot, prompt, complete)
    else:
        row = read(target)
    sha = previous.old.old.receipts.sha
    check(row["id"] == slot and row["prompt"] == prompt and row["prompt_sha256"] == sha(prompt),
          "Prompt mismatch")
    check(row["requested"]=="gpt-6.3-astra" and row["effort"]=="ultra", "Unexpected profile")
    if isinstance(row.get("raw"), str):
        check(row["answer_sha256"] == sha(row["raw"]), "Answer mismatch")
        check(len(row["raw"]) <= 8000 or row.get("error")=="oversize_response", "Oversize response")
    for k in ("input_tokens", "output_tokens", "total_tokens", "reasoning_output_tokens", "cached_input_tokens"):
        check(row.get(k) is None or type(row[k]) is int and row[k] >= 0, "Invalid usage")
    i,o = row["input_tokens"],row["output_tokens"]
    check(row["total_tokens"] == (None if None in (i,o) else i+o), "Token mismatch")
    for k,count in (("cached_input_tokens",i),("reasoning_output_tokens",o)):
        check(row.get(k) is None or count is None or row[k] <= count, "Invalid token subset")
    if row.get("error"):
        return None,row["error"],row
    check(row.get("exit")==0 and isinstance(row.get("raw"),str), "Unreported error")
    try:
        program = policy.parse(row["raw"])
    except (ValueError, TypeError, RecursionError):
        return None,"invalid_program",row
    return program,None,row


def serial(obj):
    return json.loads(json.dumps(obj, allow_nan=False))


def collect(complete=None, workers=1):
    calls = BASE/"calls"
    if (BASE/"locked.json").exists():
        complete = None
    live = complete is not None
    if live:
        check(not any((BASE/k).exists() for k in ("panel.json","results.json","frozen.json")), "Exposed")
        calls.mkdir(exist_ok=True)
        check((BASE/"slots.json").exists() or not list(calls.iterdir()), "Orphaned responses")
    check(calls.is_dir() and not calls.is_symlink(), "Missing receipt directory")
    check(all(p.is_file() and p.suffix==".json" and not p.is_symlink()
              for p in calls.iterdir()), "Ambiguous receipt")
    present = {p.stem for p in calls.iterdir()}
    plan, adaptation, blocks = episodes.development()
    config = dict(hashes=inputs(), plan=plan, timeout=360, characters=8000, paths=list(PATHS),
                  generations=list(ROUNDS), requested="gpt-6.3-astra", effort="ultra", max_workers=6)
    verify(BASE/"slots.json", serial(config), create=live)
    histories, usage = {str(c):[] for c in PATHS}, {}
    feedback = policy.gains(adaptation)
    for g in ROUNDS:
        order = sorted(PATHS, key=lambda c:(c+5*g)%len(PATHS))
        prompts = {f"g{g}-p{c}":policy.prompt(c,g,histories[str(c)]) for c in order}
        seen = prompts.keys() & present
        present -= seen
        check(not present or seen==prompts.keys(), "Incomplete earlier generation")
        data = {k:physical(calls,k,prompts[k],None) for k in seen}
        with ThreadPoolExecutor(max_workers=workers) as pool:
            jobs = {k:pool.submit(physical,calls,k,q,complete) for k,q in prompts.items() if k not in seen}
            for k,job in jobs.items():
                data[k]=job.result()
        for c in PATHS:
            path = histories[str(c)]
            slot = f"g{g}-p{c}"
            proposal,error,row = data[slot]
            usage[slot]={key:row.get(key) for key in (
                "input_tokens","output_tokens","total_tokens","cached_input_tokens","reasoning_output_tokens",
                "actual_model","cost_usd","version","seconds","reconnections","https_retry")}
            usage[slot]["error"]=error
            parent = path[-1]["retained"] if path else policy.INITIAL
            event = policy.step(parent, proposal, error, feedback, blocks[c][3*g-3:3*g],g)
            path.append(dict(event,slot=slot))
        summary = dict(Counter(p[-1]["action"] for p in histories.values()))
        print("G",g,summary,"tokens",sum(v["total_tokens"] or 0 for v in usage.values()),flush=True)
        check(summary.get("failed") != len(PATHS), "All proposals failed. Preserve the round.")
    check(not present and {p.name for p in calls.iterdir()} == {k+".json" for k in usage}, "Receipt set")
    check(config["hashes"]==inputs(), "Changed during collection")
    ledger = dict(histories=histories,usage=usage)
    verify(BASE/"decisions.json",ledger,create=live)
    lock = {p.relative_to(BASE).as_posix():digest(p) for p in
            [BASE/"slots.json", BASE/"decisions.json",*sorted(calls.iterdir())]}
    verify(BASE/"locked.json",lock,create=live)
    return ledger


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", action="store_true")
    parser.add_argument("--workers",type=int,choices=range(1,7),default=1)
    args=parser.parse_args()
    if args.collect:
        check(all(os.getenv(k,"local").strip().lower()=="local"
                  for k in ("WEBUI_V2_MODE","VENUSFACTORY_RUNTIME_MODE"))
              and os.getenv("CODEX_APP_RUNTIME_CLI_PATH"), "Desktop only")
    collect(runner.desktop.request if args.collect else None,args.workers)
