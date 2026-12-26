"""Randomized, non-inheriting sibling proposals. Offline unless collection is explicit."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import os
from pathlib import Path
import secrets

from scripts.evidence_lab import operator_packages, run_feedback_operator as run

BASE = run.BASE / "forks"
PACKETS = range(1, 61)
ARMS = ("paired", "mixed", "pooled")
check, read, verify = run.check, run.read, run.verify


def parent(i):
    return str(1+(i-1)%12)


def schedule(seed):
    check(type(seed) is str and len(seed) == 64 and bytes.fromhex(seed).hex() == seed, "Bad seed")
    def key(tag):
        return sha256(f"vf-fork-v1|{seed}|{tag}".encode("ascii")).digest()

    packets = sorted(PACKETS, key=lambda i: key(f"packet|{i}"))
    return [[(i,k) for i in packets[j:j+2]
             for k in sorted(ARMS, key=lambda a:key(f"order|{i}|{a}"))]
            for j in range(0, len(packets), 2)]


def name(i, arm):
    return f"p{i:02}-{arm}"


def sources():
    files = (Path(__file__), Path(operator_packages.__file__), BASE/"PROTOCOL.md", BASE/"DESIGN.md",
             run.BASE/"locked.json", run.BASE/"decisions.json", run.BASE/"slots.json")
    return {**run.inputs(), **{p.relative_to(run.ROOT).as_posix():run.digest(p) for p in files}}


def unexposed():
    check(not any((run.BASE/(k+".json")).exists() for k in ("panel","evaluation","losses","summary")),
          "External outcomes exposed")


def inputs():
    history = read(run.BASE/"decisions.json")["histories"]
    check(run.digest(run.BASE/"decisions.json")==read(run.BASE/"locked.json")["decisions.json"],
          "Unverified history")
    parents = {str(c):history[str(c)][0]["retained"] for c in run.PATHS}
    _, adaptation, blocks = run.episodes.development()
    prompts = operator_packages.packages(adaptation, blocks, parents)
    check(set(prompts)==set(PACKETS) and all(set(r)==set(ARMS) for r in prompts.values()),
          "Missing prompt")
    hashes = {name(i,k):sha256(t.encode()).hexdigest() for i,r in prompts.items() for k,t in r.items()}
    return prompts, parents, hashes


def register():
    unexposed()
    check(not any((BASE/k).exists() for k in ("calls","plan.json","locked.json","proposals.json")),
          "Already allocated")
    files = sources()
    run.collect()
    _, _, hashes = inputs()
    check(sources()==files, "Inputs changed")
    seed = secrets.token_hex(32)
    plan = dict(seed=seed, waves=schedule(seed), files=files, prompts=hashes, workers=6, timeout=360,
                reply_chars=8000, model="gpt-6.3-astra", effort="ultra",
                utc=datetime.now(timezone.utc).isoformat())
    verify(BASE/"plan.json",run.serial(plan),create=True)
    print("Registered",run.digest(BASE/"plan.json"),flush=True)


def allocation():
    plan = read(BASE/"plan.json")
    check(sources()==plan["files"], "Inputs changed")
    prompts, parents, hashes = inputs()
    check(plan["prompts"]==hashes and plan["waves"]==run.serial(schedule(plan["seed"])) and
          (plan["timeout"],plan["workers"],plan["reply_chars"],plan["model"],plan["effort"])==
          (360,6,8000,"gpt-6.3-astra","ultra"), "Assignment changed")
    return plan, prompts, parents


def collect(complete=None):
    live = complete is not None
    if live:
        unexposed()
        check(not (BASE/"locked.json").exists(), "Collection closed")
    plan, prompts, parents = allocation()
    calls = BASE/"calls"
    if live:
        calls.mkdir(exist_ok=True)
    check(calls.is_dir() and not calls.is_symlink() and
          all(p.is_file() and p.suffix==".json" and not p.is_symlink() and p.stem in plan["prompts"]
              for p in calls.iterdir()),"Unexpected or pending receipt")
    found = {p.stem for p in calls.iterdir()}
    results = {}
    usage = {}
    for index, wave in enumerate(plan["waves"],1):
        ids = {name(i,k) for i,k in wave}
        seen = ids & found
        found -= seen
        check(not found or seen==ids, "Gap in receipt chronology")
        check(len(seen) in (0,len(ids)), "Interrupted wave")
        if live:
            unexposed()
        with ThreadPoolExecutor(max_workers=6) as pool:
            jobs = {name(i,k):pool.submit(run.physical, calls, name(i,k), prompts[i][k], complete)
                    for i,k in wave}
            for i,k in wave:
                slot = name(i,k)
                proposal, error, row = jobs[slot].result()
                usage[slot] = {a:row.get(a) for a in (
                    "input_tokens","output_tokens","total_tokens","cached_input_tokens","reasoning_output_tokens",
                    "actual_model","cost_usd","version","seconds","reconnections","https_retry")}
                usage[slot]["error"] = error
                results[slot] = dict(packet=i, arm=k, parent=parent(i), proposal=proposal, error=error)
        ok = sum(not results[s]["error"] for s in ids)
        if live:
            print("Wave",index,"valid",ok,"known",sum(r["total_tokens"] or 0 for r in usage.values()),flush=True)
        check(ok>0,"Entire wave failed")
    check(sources()==plan["files"] and set(results)==set(plan["prompts"]) and
          {p.name for p in calls.iterdir()}=={k+".json" for k in results},"Incomplete collection")
    data = dict(results=results, parents=parents, usage=usage)
    verify(BASE/"proposals.json",run.serial(data),create=live)
    paths = [BASE/"plan.json", BASE/"proposals.json", *sorted(calls.iterdir())]
    seal = {p.relative_to(BASE).as_posix():run.digest(p) for p in paths}
    verify(BASE/"locked.json",seal,create=live)
    return data


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    opt=parser.add_mutually_exclusive_group()
    opt.add_argument("--register", action="store_true")
    opt.add_argument("--collect", action="store_true")
    args=parser.parse_args()
    if args.register:
        register()
    elif args.collect:
        check(all(os.getenv(k,"local").strip().lower()=="local"
                  for k in ("WEBUI_V2_MODE","VENUSFACTORY_RUNTIME_MODE"))
              and os.getenv("CODEX_APP_RUNTIME_CLI_PATH"), "Desktop only")
        collect(run.runner.desktop.request)
    else:
        collect()
    print("Verified")
