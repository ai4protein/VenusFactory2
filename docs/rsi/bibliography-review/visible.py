"""Partition visible seeds from the protected development evaluation.

No access to the protected references is implemented in this module.
"""
from datetime import datetime, timezone, timedelta
from http.client import IncompleteRead
from pathlib import Path
import json, secrets, time, sys

import chronology as ch
from chronology import bg, front
from review_index import DEVELOPMENT, PRIVATE
from tally import ROOT, need, wire, digest, protect

CACHE = PRIVATE/"visible"
PROTECTED = PRIVATE/"withheld"
LOG = CACHE/"requests.jsonl"
PUBLIC = ROOT/"question_requests.json"


def item_mask(hist, annual):
    excluded = {int(i) for items in annual.values() for i in items}
    need(len(excluded)==235626, "review mask")
    return excluded, hist[4]


def remove_items(items, mask):
    excluded, probes = mask
    return [i for i in items if i not in excluded and digest(str(i).encode()) not in probes]


def tie(question, candidate):
    return digest(f"seed-split-v1/{question}/{candidate}".encode("ascii")), candidate


def separate(rows, mask):
    observed, hidden = [], []
    duplicates = self_links = 0
    for row in rows:
        public = {k:row[k] for k in ("number","status","year","title","doi") if k in row}
        duplicates += row.get("duplicates",0)
        self_links += int(row.get("self_link", False))
        key = row["number"]
        if row["status"]=="covered":
            labels = remove_items(row["links"], mask)
            pool = sorted(labels,key=lambda i:tie(key,i))
            split = len(pool)//2
            public["seeds"] = sorted(pool[:split])
            hidden.append(sorted(pool[split:]))
        else:
            public["seeds"] = None
            hidden.append(None)
        observed.append(public)
    data = wire(dict(nonce=secrets.token_hex(32), hold=hidden))
    return wire(observed), data, dict(duplicates=duplicates, self_links=self_links)


def validate(rows, ids, y, mask):
    need([r["number"] for r in rows]==ids,"projection order")
    for r in rows:
        fields = {"number","status","seeds"}
        if r["status"]!="absent":
            fields.update(("year","title","doi"))
        need(set(r)==fields and r["status"] in bg.REASONS,"projection schema")
        seeds = r["seeds"]
        if r["status"]=="covered":
            need(r["year"] == y and r["title"] and type(seeds) is list and
                 all(map(bg.direction.valid,seeds)) and seeds == sorted(set(seeds)) and
                 remove_items(seeds,mask)==seeds,"visible references")
        else:
            need(seeds is None,"missing record")


def batches(roster):
    need(digest(wire(roster)) == json.loads(ch.FIRST.read_bytes())["allocation"],"question membership")
    for y in DEVELOPMENT:
        ids = roster[str(y)]
        for i in range(0,len(ids),150):
            yield y,ids[i:i+150]


def exclusive(path, data):
    need(not path.is_symlink(), "projection path")
    with path.open("xb") as f:
        f.write(data)


def acquire(y, ids, ledger, mask, live):
    url = bg.direction.address(ids)
    token = digest(url.encode())
    shown = CACHE/(token+".json")
    locked = PROTECTED/(token+".json")
    before = [r for r in ledger if r["request"]==token]
    need(not shown.is_symlink() and not locked.is_symlink(), "unexpected link")
    header = dict(plan=ch.PLAN,request=token,count=len(ids),year=y)
    for i,r in enumerate(before,1):
        need(i==r["attempt"]<=4 and all(r[k]==v for k,v in header.items()), "request")
        if "shown" in r:
            need(i==len(before) and shown.is_file() and locked.is_file() and r["status"]==200 and
                 len(r["protected"])==64, "paired projections")
            raw = shown.read_bytes()
            need(digest(raw)==r["shown"], "seed projection drift")
            rows = json.loads(raw)
            validate(rows,ids,y,mask)
            return rows
        need("failure" in r and "response" not in r and r["status"] not in (400,401,403,404,429),
             "unresolved transfer")
    need(live and not shown.exists() and not locked.exists(), "missing or orphan projection")
    for i in range(len(before),4):
        time.sleep((1,6,15,32)[i])
        record = dict(**header, attempt=i+1,utc=datetime.now(timezone.utc).isoformat())
        try:
            raw = bg.retrieve(url)
            record.update(response=digest(raw),size=len(raw),status=200)
            need(len(raw)<=16777216, "size")
            full = bg.decode(raw,y,ids)
            missing = bg.validate(full,y,ids)
            a,b,stats = separate(full,mask)
            visible = json.loads(a)
            validate(visible,ids,y,mask)
            exclusive(locked,b)
            exclusive(shown,a)
            record.update(shown=digest(a), protected=digest(b), missing=missing, **stats)
            return visible
        except (OSError, IncompleteRead, ValueError, KeyError, TypeError, AttributeError) as e:
            record.update(failure=type(e).__name__, status=getattr(e,"code",record.get("status")))
            if "response" in record or record["status"] in (400,401,403,404,429) or type(e) is ValueError:
                raise
        finally:
            ledger.append(record)
            with LOG.open("ab") as f:
                f.write(wire(record))
    raise RuntimeError("transfer limit")


def project(roster, mask, live):
    plan = list(batches(roster))
    for p in (CACHE,PROTECTED):
        if live:
            p.mkdir(mode=0o700,exist_ok=True)
        need(p.is_dir() and not p.is_symlink() and not p.parent.is_symlink(), "isolation")
    need(CACHE.resolve()!=PROTECTED.resolve() and not LOG.is_symlink(), "paired files")
    ledger = list(map(json.loads,LOG.read_bytes().splitlines())) if LOG.exists() else []
    seen = {}
    for j,(year,ids) in enumerate(plan,1):
        for item in acquire(year,ids,ledger,mask,live):
            key = item["number"]
            need(key not in seen, "duplicate review")
            seen[key] = item
        if live and (j==1 or j%10==0):
            print("Completed",j,"of",len(plan),flush=True)
    expected = [digest(bg.direction.address(ids).encode()) for _,ids in plan]
    completed = [r["request"] for r in ledger if "shown" in r]
    need(completed==expected and {r["request"] for r in ledger}==set(expected), "identity receipts")
    names = {key+".json" for key in expected}
    need({p.name for p in CACHE.iterdir()}==names|{LOG.name} and
         {p.name for p in PROTECTED.iterdir()}==names, "unpaired files")
    starts = [datetime.fromisoformat(r["utc"]) for r in ledger]
    need(all(b-a>=timedelta(seconds=1) for a,b in zip(starts,starts[1:])), "request interval")
    need(b"".join(map(wire,ledger))==LOG.read_bytes(), "log drift")
    summary = dict(protocol=ch.PLAN, eligibility=digest(ch.FIRST.read_bytes()),
                   graph=bg.PLAN, ledger=digest(LOG.read_bytes()), attempts=ledger,
                   questions=len(seen), missing=sum(r.get("missing",0) for r in ledger))
    if live:
        protect(PUBLIC,wire(summary))
    need(wire(summary)==PUBLIC.read_bytes(), "request record")
    return seen


def execute(hist, live):
    graph, questions, roster = ch.first(hist,False)
    annual = ch.old.index.census(False)
    mask = item_mask(hist,annual)
    visible = project(roster,mask,live)
    need(set(visible)=={i for year in DEVELOPMENT for i in roster[str(year)]}, "question set")
    nodes = ch.make_identities(graph,questions,visible,original=roster)
    selected, flow = ch.run(hist,nodes,roster)
    return selected, flow, graph, visible, mask


if __name__ == "__main__":
    need(sys.argv[1:] in (["--acquire"],["--verify"]), "mode")
    groups, _, _, _, _ = execute(ch.historical(), sys.argv[1]=="--acquire")
    print("Retained questions", [len(groups[y]) for y in DEVELOPMENT])
