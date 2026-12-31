"""Full-frame identity exclusions without accessing a new study's assignments."""
from collections import Counter
import contextlib
import io
import json
import os
from pathlib import Path
import sys

import admission
import catalogue as c
import edition
import frame
import reading
import reserve
import trial_format as trial
from catalogue import HERE, PRIVATE, need, new, read, pack, sha

PREVIOUS=HERE.parent/"adaptive-audit"
ORIGINAL=sys.path[:]
try:
    sys.path.insert(0,str(PREVIOUS))
    import past_identity as prior
    import extend_records as extension
    import screen_records as previous_screen
finally:
    sys.path[:]=ORIGINAL

EDITION="01e2b69e21b84aed8c498829a5336d4890514f095dd26957d7fc83488ac1dde8"
PLAN=HERE/"identity_scan.lock"
REPORT=HERE/"identity_scan.json"
ROSTER=PRIVATE/"unexposed.json"
FILES=("HISTORY.md","identity_scan.py","test_identity_scan.py","edition.lock","edition.json",
       "edition.jsonl","reading.py","edition.py","reserve.py","admission.json","frame.json",
       "admission.py","trial_format.py","frame.py","catalogue.py")
SCRIPTS=("past_identity.py","collect_records.py","extend_records.py","screen_records.py",
         "calendar_counts.py","pooled_collection.json","extension.lock","eligibility.lock")
ROOTS=("catalogue","first_input","second_input","pilot_identity","pilot_venue")
SIZE=(7470000,7560000)


def protect():
    prior.identity_only()
    forbidden={"assignment.json","proposals.json","archive.json","scores.json","outcomes.json"}

    def rule(event,args):
        if event in {"socket.connect","socket.getaddrinfo","os.system","subprocess.Popen"}:
            raise PermissionError("offline only")
        if event=="open" and isinstance(args[0],(bytes,str,os.PathLike)):
            p=Path(os.path.abspath(os.fsdecode(args[0])))
            if p.is_relative_to(PREVIOUS) and (p.name in forbidden or p.name.startswith(("track_","mix_"))):
                raise PermissionError("assignments and decisions")
            if p.is_relative_to(PRIVATE) and p.relative_to(PRIVATE).parts:
                if p.relative_to(PRIVATE).parts[0] in ("tokens","positions","scored","models","writing"):
                    raise PermissionError("identity files only")

    sys.addaudithook(rule)


def method():
    need(sha(read(edition.REPORT))=="a2f44c42c03725e02423e1862461833a495dc0eb5af76c09fcf9ed3afb359284")
    need(sha(read(edition.LOCK))==EDITION)
    return dict(files=c.hashes(FILES),past={k:sha(read(PREVIOUS/k)) for k in SCRIPTS},
                history=previous_screen.HISTORY,counts=list(SIZE),order=list(ROOTS),
                source=sha(read(HERE.parent/"journal-transfer"/"journal_source.py")),
                inventory=sha(read(HERE.parent/"heading-link"/"heading_history.py")))


def eligible():
    pool,first=reserve.plan()
    second=edition.frozen(EDITION)
    previous=first+second
    groups={r["cluster"] for r in previous}
    need(len(groups)==40)
    chosen=[r for r in pool if r["cluster"] not in groups]
    need(len(chosen)==445 and len({r["cluster"] for r in chosen})==171)
    keys={v for r in previous for v in reading.record_tags(r)}
    meta=trial.recover(edition.FIRST)+edition.verify(EDITION)
    journal=set()
    authors=set()
    for row in previous:
        journal.update(row["serials"])
    for data in meta:
        result=data["result"]
        if result["state"]=="parsed":
            keys.update(result["meta"]["keys"])
            keys.update(result["reference_keys"])
            journal.update(result["meta"]["serials"])
            authors.update(result["meta"]["authors"])
    return chosen,keys,journal,authors


class Matcher:
    """Only compare signatures. No article features, ranks or answers are returned."""

    def __init__(self,keys):
        self.typed=set(keys)
        need(all(k[0] in "atdrp" and len(k)==65 for k in keys))
        self.titles={v[1:] for v in keys if v[0]=="t"}
        self.ascii={v[1:] for v in keys if v[0]=="a"}
        self.doi={v[1:] for v in keys if v[0]=="d"}
        self.canonical={v[1:] for v in keys if v[0]=="r"}
        self.pmc={v[1:] for v in keys if v[0]=="p"}

    def lookup(self,values):
        return {v for v in self.typed if prior.history.compact(v) in values}

    def stream(self,iterator,size):
        count=0
        found=set()
        key=reading.key
        for k,row in iterator:
            need(k==count)
            count+=1
            number,pmcs,title,ascii_title,dois,_,payload=row
            if title and title in self.titles:
                found.add("t"+title)
            if ascii_title and ascii_title in self.ascii:
                found.add("a"+ascii_title)
            med=key("med/"+number)
            if med in self.canonical:
                found.add("r"+med)
            for x in pmcs:
                if (p:=key(x.lower())) in self.pmc:
                    found.add("p"+p)
            for doi,tag in dois:
                if doi in self.doi:
                    found.add("d"+doi)
                if tag in self.canonical:
                    found.add("r"+tag)
            if payload and payload[4] in self.canonical:
                found.add("r"+payload[4])
        need(count==size and found<=self.typed)
        return found


def previous(keys):
    checker=Matcher(keys)
    with contextlib.redirect_stdout(io.StringIO()):
        pages=extension.public()
        pilot=previous_screen.pilot_hashes()
        book,known,names,facts=prior.earlier()
    need(len(pages)==252 and len(book)==249 and len(pilot)==180000)
    need(sha(pack(facts))==previous_screen.HISTORY)
    need(len({p["source"] for p in (*pages,*book)})==501)
    earlier=checker.lookup(known.aliases|pilot)
    authors=names|known.authors
    del known,names
    print("identity scan",SIZE[0],flush=True)
    first=checker.stream(prior.src.stream(book),SIZE[0])
    print("identity scan",SIZE[1],flush=True)
    second=checker.stream(extension.scan(pages),SIZE[1])
    details=dict(parts=[len(book),len(pages)],positions=list(SIZE),preliminary=len(pilot),
                 earlier=sha(pack(facts)),signatures=len(authors))
    return dict(catalogue=earlier,first_input=first,second_input=second),authors,details


def screen(candidates,found,pilot_journals):
    flow=Counter(dict.fromkeys((*ROOTS,"retained"),0))
    marginal=Counter()
    out=[]
    for r in candidates:
        tags=reading.record_tags(r)
        hits={k for k,v in found.items() if not tags.isdisjoint(v)}
        if not pilot_journals.isdisjoint(r["serials"]):
            hits.add("pilot_venue")
        marginal.update(hits)
        why=next((k for k in ROOTS if k in hits),"retained")
        flow[why]+=1
        if why=="retained":
            out.append(r)
    need(sum(flow.values())==len(candidates) and flow["retained"]==len(out))
    stats=dict(flow=flow,marginal=marginal,kept=Counter(r["stratum"] for r in out),
               components=len({r["cluster"] for r in out}),pool=sha(pack(out)))
    return out,stats


def replay(pin,build=False):
    need(sha(read(PLAN))==pin and read(PLAN)==pack(method()))
    if build:
        need(not any(p.exists() for p in (REPORT,ROSTER)))
    with contextlib.redirect_stdout(io.StringIO()):
        candidates,pilot,serials,_=eligible()
    keys={v for r in candidates for v in reading.record_tags(r)}
    found,_,facts=previous(keys)
    found["pilot_identity"]=pilot
    out,summary=screen(candidates,found,serials)
    summary.update(plan=pin,index=facts)
    if build:
        new(ROSTER,out)
        new(REPORT,summary)
    need(read(REPORT)==pack(summary) and read(ROSTER)==pack(out))
    print("flow",dict(summary["flow"]),"components",summary["components"],"report",sha(read(REPORT)))


def checked(pin):
    need(read(PLAN)==pack(method()) and sha(read(PLAN))==pin)
    obj=json.loads(read(REPORT))
    data=read(ROSTER)
    need(obj["plan"]==pin and obj["pool"]==sha(data))
    pool=json.loads(data)
    need(len(pool)==obj["flow"]["retained"] and data==pack(pool))
    return pool


if __name__=="__main__":
    protect()
    if sys.argv[1:]==["--plan"]:
        need(not any(p.exists() for p in (REPORT,ROSTER)))
        new(PLAN,method())
        print("plan",sha(read(PLAN)))
    else:
        need(len(sys.argv)==3 and sys.argv[1] in ("--scan","--verify"))
        replay(sys.argv[2],sys.argv[1]=="--scan")
