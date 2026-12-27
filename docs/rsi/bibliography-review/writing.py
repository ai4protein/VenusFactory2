"""One-way writer interface. Only validated aggregate numbers and programs."""
from concurrent.futures import ThreadPoolExecutor
import json
import math
from pathlib import Path
import sys

import learning
from tally import need, wire, digest, ROOT, protect

sys.path.insert(0,str(ROOT.parent/"version-links"))
from metering import delivery, verify
import delivery_bank as receipts
sys.path.pop(0)

ARMS = ("linked","concealed","reassigned","fresh")
LINES = range(6)
PLAN = "7d26f62eee33f5611fe472a210a8c9b58c52d1d63e987d0eccca1813d60f78f3"
PROMPT = ROOT/"writer.txt"
BASE = ROOT/"DEVELOPMENT.md"
TEXT = "7afb6f17bcaabe2a6a4bb1e3add64cb87d4098eae4cdc8be64bd6aef7a3a2d88"
STOP = receipts.STOP | {"invalid_cli_version","transport_exception","invalid_usage","duplicate_turn",
                         "invalid_event","unexpected_message","invalid_completion","after_completion",
                         "invalid_thread","event_limit","missing_start","pipe_in",
                         "pipe_out","pipe_err","pipe_unclosed"}


def vectors(x,n,counts=False):
    need(type(x) is list and len(x)==n,"report length")
    for item in x:
        if counts:
            need(type(item) is int and 0<=item<=20,"action count")
        else:
            number(item)


def number(x):
    need(type(x) in (int,float) and math.isfinite(x) and abs(x)<=100,"report range")


def report(x):
    if x is None:
        return
    need(type(x) is dict and set(x)==set("solo forced realized actions errors costs upper".split()),
         "report structure")
    vectors(x["solo"],12)
    number(x["forced"])
    number(x["realized"])
    vectors(x["actions"],4,True)
    vectors(x["errors"],6,True)
    vectors(x["costs"],6)
    if x["upper"] is not None:
        row = x["upper"]
        need(type(row) is dict and set(row)=={"gains","action","costs"},"upper")
        vectors(row["gains"],4)
        vectors(row["costs"],6)
        learning.bounded(row["action"],0,3)


def prompt(text, arm, line, history):
    need(line in LINES and arm in ARMS and len(history)<=4,"line")
    items = []
    source = (line+1)%6 if arm=="reassigned" else line
    if arm!="fresh":
        for gen in history:
            program = gen[arm][line]["program"]
            if program is not None:
                learning.validate(program)
            message = None if arm=="concealed" else gen[arm][source]["report"]
            report(message)
            items.append(dict(submitted=program,report=message))
    return text+"\n"+wire(dict(line=line,history=items)).decode("ascii")


def waves(g):
    need(type(g) is int and 1<=g<=5,"generation")
    groups = []
    for p in range(1 if g==1 else 4):
        group = []
        for k in LINES:
            i = k if g==1 else (k+p+g)%6
            arm = ARMS[0] if g==1 else ARMS[(p+i+g)%4]
            group.append((arm,i))
        groups.extend((group[:3],group[3:]))
    return groups


def slot(g,arm,i):
    return f"g{g}-{arm}-{i}"


def project(path, key, message):
    blob = path.read_bytes()
    row = json.loads(blob,object_pairs_hook=delivery._unique)
    need(type(row) is dict and row["id"]==key and row["prompt"]==message and
         row["prompt_sha256"]==digest(message.encode()) and row["requested"]==delivery.MODEL and
         row["effort"]==delivery.EFFORT and type(row["timeout_limit"]) is int
         and row["timeout_limit"]==receipts.TIMEOUT,"profile or prompt")
    receipts._validate(row)
    verify(row)
    public = {k:row.get(k) for k in receipts.PUBLIC}
    public.update(receipt=digest(blob),program=None,observed_effort=row.get("observed_effort"),
                  usage_events=row.get("usage_events",[]))
    raw = row["raw"]
    if row["error"] is not None:
        need(raw is None,"answer on failure")
        return public
    need(type(raw) is str and len(raw)==row["response_characters"]<=delivery.LIMIT and
         digest(raw.encode())==row["answer_sha256"],"answer integrity")
    obj = json.loads(raw,object_pairs_hook=delivery._unique)
    need(type(obj) is dict and set(obj)==set(receipts.FIELDS) and
         all(type(v) is str and v.strip() for v in obj.values()), "answer type")
    try:
        tree = learning.parse(obj["program"])
    except (ValueError,TypeError,RecursionError):
        public["error"] = "invalid_program"
    else:
        public.update(program=tree,formula_digest=learning.fingerprint(tree))
    return public


def usage(rows):
    totals = {}
    for key in delivery.COUNTERS:
        known = [row[key] for row in rows if row[key] is not None]
        totals[key] = dict(known=sum(known),unknown=len(rows)-len(known))
    return totals


def conduct(vault, history, live=False):
    need(type(live) is bool and not vault.is_symlink() and vault.is_dir(),"vault")
    need(digest(BASE.read_bytes())==PLAN and delivery.MODEL=="gpt-6.3-astra"
         and delivery.EFFORT=="ultra" and receipts.TIMEOUT==720 and delivery.LIMIT==8000,"contract")
    payload = PROMPT.read_bytes()
    need(not PROMPT.is_symlink() and digest(payload)==TEXT, "writer template")
    template = payload.decode("ascii")
    g = len(history)+1
    plan = waves(g)
    folder = vault/("writer-"+str(g))
    out = vault/f"calls-{g}.json"
    stop = vault/f"stopped-{g}.json"
    need(not out.is_symlink() and not stop.is_symlink(),"marker links")
    log = vault/("waves-"+str(g))
    if live and not out.exists() and not stop.exists():
        folder.mkdir(mode=0o700,exist_ok=True)
        log.mkdir(mode=0o700,exist_ok=True)
    need(log.is_dir() and not log.is_symlink(),"wave log")
    need(folder.is_dir() and not folder.is_symlink(),"writer path")
    order = [slot(g,*pair) for group in plan for pair in group]
    names = {p.name for p in folder.iterdir()}
    need(names=={k+".json" for k in order[:len(names)]} and len(names)%3==0,"interrupted wave")
    if out.exists():
        need(out.is_file() and not stop.exists() and len(names)==len(order),"terminal integrity")
    if stop.exists():
        need(stop.is_file() and names=={k+".json" for k in json.loads(stop.read_bytes())},
             "stop integrity")
    need(set(log.iterdir())=={log/f"{j}.{suffix}" for j in range(len(names)//3)
                              for suffix in ("start","done")},"incomplete reservations")
    rows = {}
    for j,group in enumerate(plan):
        prompts = {slot(g,a,i):prompt(template,a,i,history) for a,i in group}
        paths = {k:folder/(k+".json") for k in prompts}
        receipts._check_paths(paths)
        start,done = log/f"{j}.start",log/f"{j}.done"
        reservation = wire({k:digest(msg.encode()) for k,msg in prompts.items()})
        launch = not all(p.is_file() for p in paths.values())
        if launch:
            need(live and not out.exists() and not stop.exists() and not any(p.exists() for p in paths.values())
                 and not start.is_symlink() and not done.is_symlink(),"missing delivery")
            with start.open("xb") as stream:
                stream.write(reservation)
            with ThreadPoolExecutor(max_workers=len(paths)) as pool:
                jobs = [pool.submit(delivery.invoke,p,k,prompts[k],receipts.FIELDS,
                                    timeout=receipts.TIMEOUT) for k,p in paths.items()]
                for job in jobs:
                    job.result()
            receipts._check_paths(paths)
        group_rows = {k:project(p,k,prompts[k]) for k,p in paths.items()}
        commitments = wire({k:r["receipt"] for k,r in group_rows.items()})
        if launch:
            with done.open("xb") as stream:
                stream.write(commitments)
        need(not start.is_symlink() and not done.is_symlink() and start.read_bytes()==reservation and
             done.read_bytes()==commitments,"wave integrity")
        rows.update(group_rows)
        if live:
            print("writer",g,j+1,len(rows),[r["error"] for r in group_rows.values()],
                  usage(list(rows.values()))["total_tokens"],flush=True)
        if any(STOP.intersection(r["problems"]) for r in group_rows.values()):
            if live:
                protect(vault/f"stopped-{g}.json",wire(rows))
            raise ValueError("delivery stop")
    results = dict(plan=PLAN,generation=g,template=digest(template.encode()),order=order,
                   requested=delivery.MODEL,effort=delivery.EFFORT,timeout=receipts.TIMEOUT,
                   characters=delivery.LIMIT,usage=usage(list(rows.values())),slots=rows)
    need(not stop.exists(),"unexpected stop record")
    if live:
        protect(out,wire(results))
    need(out.is_file() and not out.is_symlink() and out.read_bytes()==wire(results),"calls changed")
    return results


def submissions(calls):
    gen = calls["generation"]
    return {a:[calls["slots"][slot(gen,ARMS[0] if gen==1 else a,i)]["program"]
               for i in LINES] for a in ARMS}
