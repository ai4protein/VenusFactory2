"""Local opt-in desktop collection and offline per-slot replay."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import secrets
import numpy as np

from agent.scientist.evidence_lab import sibling as policy
from scripts.evidence_lab import sibling_prompt as prompt, sibling_panels as panels
from scripts.evidence_lab import run_feedback as runner

ROOT = runner.ROOT
BASE = ROOT / "docs/rsi/sibling-study"
WORKERS = 6
check, sha, save = runner.check, runner.sha, runner.save
PROFILE = dict(model="gpt-6.3-astra", effort="ultra", seconds=360, maximum_chars=8000,
               workers=WORKERS, paths=12, generations=5, arms=list(prompt.ARMS))


def read(path):
    check(path.is_file() and not path.is_symlink(), "Invalid input "+str(path.name))
    return json.loads(path.read_bytes(), object_pairs_hook=policy.unique)


def digest(path):
    check(path.is_file() and not path.is_symlink(), "Invalid input "+str(path.name))
    return sha(path.read_bytes().replace(b"\r\n", b"\n"))


def sources():
    files = [Path(m.__file__) for m in (prompt, panels, panels.lineage, panels.episodes,
                                        runner, runner.desktop, policy)]
    files.extend([Path(__file__), BASE/"PROTOCOL.md", panels.BASE/"decisions.json",
                  Path(policy.__file__).with_name("screening.py"),
                  Path(policy.__file__).with_name("feedback_attribution.py"),
                  Path(runner.desktop.__file__).with_name("accounting.py")])
    files.extend(ROOT/f for f in panels.episodes.SOURCES)
    return {p.relative_to(ROOT).as_posix():digest(p) for p in files}


def panel_digest(data):
    body = np.asarray([data[p] for p in range(1,13)],dtype="<i8")
    check(body.shape == (12,5,8,48,7), "Panel dimensions")
    return sha(body.tobytes())


def register():
    check({p.name for p in BASE.iterdir()} == {"PROTOCOL.md"}, "Not a fresh allocation")
    plan = dict(seed=secrets.token_hex(32), at=runner.utc(), profile=PROFILE, sources=sources(),
                numeric="a4749df967c63563ac3a92165f162c748679f31f3d19c452ea00ac510424bf33")
    save(BASE/"plan.json",plan)
    print("Registered",digest(BASE/"plan.json"))


def response(path, slot, text, complete):
    if path.exists():
        row = read(path)
    else:
        check(complete is not None and not path.with_suffix(".pending").exists(),
              "Missing or ambiguous request "+slot)
        row = runner.invoke(path, slot, text, complete)
    check(row["id"] == slot and row["prompt"] == text and row["prompt_sha256"] == sha(text.encode()),
          "Crossed prompts")
    check((row["requested"],row["effort"]) == ("gpt-6.3-astra","ultra"), "Wrong profile")
    raw = row.get("raw")
    error = row.get("error")
    if type(raw) is str:
        check(sha(raw.encode()) == row["answer_sha256"], "Broken answer")
        check(len(raw)<=8000 or error=="oversize_response", "Oversized reply")
    keys = ["input_tokens","output_tokens","total_tokens","cached_input_tokens","reasoning_output_tokens"]
    items = [row.get(k) for k in keys]
    check(all(v is None or type(v) is int and v>=0 for v in items), "Usage not integral")
    i,o,t,c,r = items
    check(t==(None if i is None or o is None else i+o)
          and (c is None or i is None or c<=i) and (r is None or o is None or r<=o), "Invalid accounting")
    usage = {k:row.get(k) for k in keys+["version","actual_model","seconds","cost_usd",
                                          "reconnections","https_retry","exit"]}
    program = None
    if not error:
        check(row.get("exit")==0 and type(raw) is str, "Undeclared delivery failure")
        try:
            program = policy.parse(raw)
        except (TypeError,ValueError,RecursionError):
            error = "invalid_program"
    return program,dict(usage,error=error)


def preserve(path, obj, live):
    if live and not path.exists():
        save(path,obj)
    check(read(path) == obj,"Replay mismatch in "+path.name)


def replay(base, data, plan, complete=None):
    live = complete is not None
    folder = base/"calls"
    seed = plan["seed"]
    check(len(seed)==64 and bytes.fromhex(seed).hex()==seed, "Invalid seed")
    check(plan["profile"]==PROFILE and plan["numeric"]==panel_digest(data), "Wrong collection")
    if live:
        check(not (base/"sealed.json").exists(), "Closed study")
        folder.mkdir(exist_ok=True)
    check(folder.is_dir() and not folder.is_symlink()
          and all(p.is_file() and not p.is_symlink() and p.suffix==".json" for p in folder.iterdir()),
          "Multiple or interrupted receipts")
    found = {p.stem for p in folder.iterdir()}
    histories = {f"{p}-{a}":[] for p in range(1,13) for a in prompt.ARMS}
    usage, order = {}, []
    masks = {g:panels.failures(g) for g in set(prompt.ARCHIVE)}
    for g in range(1,6):
        jobs, meta = prompt.allocation(seed,g,histories,data,masks.__getitem__)
        ids = list(jobs)
        order.append(ids)
        seen = found.intersection(ids)
        found -= seen
        check(not found or len(seen)==len(ids), "Receipts beyond unfinished generation")
        answers = {}
        for i in range(0,len(ids),WORKERS):
            wave = ids[i:i+WORKERS]
            check(not seen.intersection(ids[i+WORKERS:]) or set(wave)<=seen, "Skipped wave")
            with ThreadPoolExecutor(max_workers=WORKERS) as pool:
                tasks = {k:pool.submit(response,folder/(k+".json"),k,jobs[k],complete) for k in wave}
                for k, task in tasks.items():
                    answers[k], usage[k] = task.result()
            if live:
                errors = sum(bool(usage[k]["error"]) for k in wave)
                print(f"G{g} {i+len(wave)}/{len(ids)} physical {len(usage)}, wave failures {errors}",flush=True)
        for key, info in meta.items():
            path = int(key.split("-")[0])
            slot = info["slot"]
            parent = info["parent"]
            proposal = answers[slot]
            if g == 1:
                current, action, diff = proposal or parent, "initial" if proposal else "failed", [0]*8
            else:
                current, action, diff = policy.install(parent,proposal,data[path][g-1])
            histories[key].append(dict(info, proposal=proposal, retained=current, action=action,
                                       error=usage[slot]["error"], diff=diff))
    check(not found and {p.name for p in folder.iterdir()}=={k+".json" for k in usage},
          "Stray delivery")
    return dict(histories=histories, usage=usage, order=order)


def collect(complete=None):
    live = complete is not None
    plan = read(BASE/"plan.json")
    check(plan["sources"]==sources(), "Changed code or inputs")
    data = panels.development()
    ledger = replay(BASE,data,plan,complete)
    check(plan["sources"]==sources() and read(BASE/"plan.json")==plan, "Changed during execution")
    preserve(BASE/"ledger.json",ledger,live)
    seal = {p.relative_to(BASE).as_posix():digest(p) for p in
            [BASE/"plan.json",BASE/"ledger.json",*sorted((BASE/"calls").iterdir())]}
    preserve(BASE/"sealed.json",seal,live)
    print("Replayed",len(ledger["usage"]),"physical requests",digest(BASE/"sealed.json"),flush=True)
    return ledger


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_mutually_exclusive_group()
    commands.add_argument("--register",action="store_true")
    commands.add_argument("--collect",action="store_true")
    args = parser.parse_args()
    if args.register:
        register()
    elif args.collect:
        check(all(os.getenv(key,"local").strip().lower()=="local"
                  for key in ("WEBUI_V2_MODE","VENUSFACTORY_RUNTIME_MODE"))
              and Path(os.getenv("CODEX_APP_RUNTIME_CLI_PATH","")).is_file(),"Local desktop only")
        collect(runner.desktop.request)
    else:
        collect()
