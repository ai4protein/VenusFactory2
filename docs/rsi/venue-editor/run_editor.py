"""Opt-in offline study. No website or hosted calls are enabled here."""
from concurrent.futures import ThreadPoolExecutor
import argparse
import json
import os
from pathlib import Path
import secrets
import numpy as np

from scripts.evidence_lab import run_feedback as runner
import evolution as e
from support import s

HERE = e.HERE

check, sha, save = runner.check, runner.sha, runner.save
PROFILE = dict(model="gpt-6.3-astra", effort="ultra", seconds=360, maximum_chars=8000,
               workers=6, paths=e.PATHS, generations=e.GENS, arms=list(e.ARMS))


def read(path):
    check(path.is_file() and not path.is_symlink(), "Missing or indirect file")
    return json.loads(path.read_bytes(),object_pairs_hook=s.unique)


def digest(path):
    check(path.is_file() and not path.is_symlink(),"Missing or indirect source")
    return sha(path.read_bytes().replace(b"\r\n", b"\n"))


def sources():
    deps = [Path(m.__file__) for m in (e, runner, runner.desktop, s)]
    deps += [Path(s.__file__).with_name("screening.py"), Path(runner.desktop.__file__).with_name("accounting.py")]
    deps += [HERE/n for n in ("PROTOCOL.md","instruction.txt","development.json","support.json",
                              "run_editor.py","DESIGN.md","roster.json","routing.json")]
    deps += [e.PILOT/n for n in ("support.py","parents.py","check_support.py")]
    deps += [HERE/n for n in ("inventory.json","split-lock.json","verification.json","metadata.jsonl",
                              "check_votes.py","scalar_editor.py","check_ledger.py","decisions.py",
                              "supervision.py","trajectories.py","uncertainty.py","assess.py",
                              "OVERLAP.md","prior_venues.py","freshness.json")]
    deps += [Path(m.__file__) for m in (runner.notebook, runner.prompts)]
    frozen = read(HERE/"split-lock.json")
    from partition import bindings
    check(bindings()==frozen,"Changed source population or estimator")
    return {**frozen,**{p.relative_to(runner.ROOT).as_posix():digest(p) for p in deps}}


def prerequisites():
    from check_support import verify
    panel = read(HERE/"development.json")
    summary = read(HERE/"support.json")
    result = verify(panel,summary)
    prior = read(HERE/"verification.json")
    check(prior["support"]==result and prior["fit"]["verified"] and prior["coefficients"]["verified"]
          and prior["development"]==digest(HERE/"development.json")
          and prior["summary"]==digest(HERE/"support.json"),"Unbound development results")
    inv,roster = read(HERE/"inventory.json"),read(HERE/"roster.json")
    check(inv["eligible"] and inv["train"]==roster["train"]["n"]>=2500
          and min(roster[k]["journals"] for k in ("one","two"))>=100
          and inv["receipts"]["archive"]==digest(HERE/"metadata.jsonl"), "Failed sample")
    check(result["adequate"] and result["journals"]==inv["development"]==roster["dev"]["journals"]
          and result["journals"] in (300,360,420) and result["blocks"]==roster["dev"]["blocks"]
          and prior["coefficients"]["articles"]==roster["dev"]["n"]==result["blocks"]*24,
          "Failed support")
    return result


def register():
    check(not (HERE/"calls").exists() and not (HERE/"sealed.json").exists(),"Already started")
    prerequisites()
    save(HERE/"registration.json",dict(seed=secrets.token_hex(32), at=runner.utc(),
                                      profile=PROFILE, sources=sources()))
    print("Registered",digest(HERE/"registration.json"))


def response(path, slot, text, complete):
    if path.exists():
        row = read(path)
    else:
        check(complete is not None and not path.with_suffix(".pending").exists(),"Missing or ambiguous request")
        row = runner.invoke(path,slot,text,complete)
    check(row["id"]==slot and row["prompt"]==text and row["prompt_sha256"]==sha(text.encode()),
          "Prompt mismatch")
    check((row["requested"],row["effort"])==("gpt-6.3-astra","ultra"),"Wrong profile")
    raw,err = row.get("raw"),row.get("error")
    check(not row.get("model_unavailable") or bool(err),"Unavailable model returned as success")
    check(err!="timeout" or (raw is None and "exit" not in row),"Invalid timeout")
    check(err!="transport_exception" or ("raw" not in row and "answer_sha256" not in row),
          "Ambiguous exception")
    check("version" not in row or type(row["version"]) is str and row["version"].strip(),
          "Invalid CLI version")
    if type(raw) is str:
        check(sha(raw.encode()) == row["answer_sha256"],"Reply changed")
        check(len(raw)<=8000 or err=="oversize_response","Reply too long")
    fields = ["input_tokens","output_tokens","total_tokens","cached_input_tokens","reasoning_output_tokens"]
    values = [row.get(k) for k in fields]
    check(all(v is None or type(v) is int and v>=0 for v in values),"Invalid token counts")
    i,o,t,c,r = values
    check(t==(None if i is None or o is None else i+o) and (c is None or i is None or c<=i)
          and (r is None or o is None or r<=o),"Invalid usage")
    details = fields+["version","actual_model","seconds","cost_usd","reconnections","https_retry","exit"]
    program = None
    if not err:
        check(row.get("exit")==0 and type(raw) is str,"Undeclared failure")
        try:
            program = s.parse(raw)
        except (TypeError,ValueError,RecursionError):
            err = "invalid_program"
    return program,dict({k:row.get(k) for k in details},error=err)


def preserve(path, obj, live):
    if live and not path.exists():
        save(path,obj)
    check(read(path) == obj,"Replay mismatch in "+path.name)


def question(head, history, path, g, arm, seed, blocks):
    source = arm if arm in ("rotated","masked","fixed") else "real"
    previous = history[f"{path}-{source}"]
    parent = previous[-1]["installed"] if previous else s.DEFAULT
    notes, moved = [], 0
    for j, entry in enumerate(previous,1):
        program = entry["installed"]
        table,changed = e.intervention(program,blocks[path,j][0],seed,path,j,arm)
        audit = e.outer_record(entry,arm in ("masked","hidden"))
        notes.append(dict(g=j,program=program,action=entry["action"],table=table,outer=audit))
        moved += changed
    return e.question(head,path,g,notes,parent),parent,moved


def allocate(head,history,g,seed,blocks):
    jobs,meta,shared = {}, {}, {}
    cells = [(p,a) for p in range(1,e.PATHS+1) for a in e.ARMS]
    for path,arm in sorted(cells,key=lambda v:e.rank("jobs",seed,g,*v)):
        text,parent,moved = question(head,history,path,g,arm,seed,blocks)
        token = (text,arm=="repeat" and g>1)
        slot = shared.setdefault(token,f"g{g}-p{path:02}-{arm}")
        jobs[slot] = text
        meta[path,arm] = (slot,parent,moved)
    return jobs,meta


def replay(base,data,plan,head,complete=None):
    live = complete is not None
    seed = plan["seed"]
    check(len(seed)==64 and bytes.fromhex(seed).hex()==seed and plan["profile"]==PROFILE,"Wrong plan")
    folder = base/"calls"
    if live:
        check(not (base/"sealed.json").exists(),"Closed study")
        folder.mkdir(exist_ok=True)
    check(folder.is_dir() and not folder.is_symlink() and
          all(f.is_file() and not f.is_symlink() and f.suffix==".json" for f in folder.iterdir()),
          "Multiple or interrupted receipts")
    found = {f.stem for f in folder.iterdir()}
    history = {f"{p}-{a}":[] for p in range(1,e.PATHS+1) for a in e.ARMS}
    order,usage,blocks = [],{},{}
    workers = PROFILE["workers"]
    for g in range(1,e.GENS+1):
        jobs,meta = allocate(head,history,g,seed,blocks)
        ids = list(jobs)
        order.append(ids)
        seen = found.intersection(ids)
        found -= seen
        check(not found or len(seen)==len(ids),"Skipped generation")
        answers = {}
        for i in range(0,len(ids),workers):
            wave = ids[i:i+workers]
            check(not seen.intersection(ids[i+workers:]) or set(wave)<=seen,"Skipped wave")
            with ThreadPoolExecutor(max_workers=workers) as pool:
                tasks = {k:pool.submit(response,folder/(k+".json"),k,jobs[k],complete) for k in wave}
                for k,task in tasks.items():
                    answers[k],usage[k] = task.result()
            if live:
                errors = sum(bool(usage[k]["error"]) for k in wave)
                print(f"G{g} {i+len(wave)}/{len(ids)} requested {len(usage)}, failed this wave {errors}",flush=True)
        for path in range(1,e.PATHS+1):
            blocks[path,g] = e.inputs(data,seed,path,g)
        for (p,arm),(k,parent,moved) in meta.items():
            child = answers[k]
            if g==1:
                current,action,change = child or parent,"initial" if child else "failed",[0]*6
            else:
                current,action,change = e.install(parent,child,blocks[p,g],fixed=arm=="fixed")
            entry = dict(slot=k,parent=parent,child=child,installed=current,action=action,
                         differences=change,reassigned=moved)
            history[f"{p}-{arm}"].append(entry)
    check(not found,"Extra receipts")
    check({p.name for p in folder.iterdir()}=={k+".json" for k in usage},
          "Receipts changed during run")
    check(read(base/"registration.json")==plan,"Registration changed during run")
    if base==HERE:
        check(plan["sources"]==sources(),"Sources changed during run")
    ledger = dict(history=history,order=order,usage=usage)
    preserve(base/"ledger.json",ledger,live)
    seal = {p.relative_to(base).as_posix():digest(p) for p in
            [base/"registration.json",base/"ledger.json",*sorted(folder.iterdir())]}
    preserve(base/"sealed.json",seal,live)
    print("Replayed",len(usage),"requests",digest(base/"sealed.json"))
    return ledger


def run(live=False):
    plan = read(HERE/"registration.json")
    check(plan["sources"]==sources(),"Changed protocol")
    prerequisites()
    if live:
        check(all(os.getenv(k,"local").strip().lower()=="local" for k in
                  ("WEBUI_V2_MODE","VENUSFACTORY_RUNTIME_MODE")) and
              Path(os.getenv("CODEX_APP_RUNTIME_CLI_PATH","")).is_file(),"Local desktop only")
    return replay(HERE,read(HERE/"development.json"),plan,(HERE/"instruction.txt").read_text(encoding="utf8"),
                  runner.desktop.request if live else None)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_mutually_exclusive_group()
    commands.add_argument("--register",action="store_true")
    commands.add_argument("--collect",action="store_true")
    args = parser.parse_args()
    if args.register:
        register()
    else:
        run(args.collect)
