"""Reconcile public intake logs, first reasons for exclusion, and crossed design sizes."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parent
TOPICS=("proteomics","classes")
COLLECTIONS=("calendar","frame","abstracts","scope","admission","format","edition","corpus")


def need(check):
    if not check:
        raise ValueError("public sampling counts")


def data(name):
    p=ROOT/name
    need(p.parent==ROOT and p.resolve()==p)
    return p.read_bytes()


def hash_of(file):
    return sha256(data(file)).hexdigest()


def inventory(name):
    need(name in COLLECTIONS)
    anchor="reservation" if name=="format" else name
    report=json.loads(data(name+".json"))
    entries=list(map(json.loads,data(name+".jsonl").splitlines()))
    need(hash_of(name+".jsonl")==report["ledger"] and hash_of(anchor+".lock")==report["plan"])
    need(entries[0]["event"]=="plan" and entries[0]["digest"]==report["plan"])
    need(entries[-1]["event"]=="complete")
    events=Counter(x["event"] for x in entries)
    need(events["start"]==events["failed"]+events["received"])
    if name in ("format","edition","corpus"):
        for topic in TOPICS:
            states=Counter(x["state"] for x in entries if x["event"]=="stored" and x["group"]==topic)
            need(dict(states)==report["groups"][topic]["states"])
        failures=[x["http"] for x in entries if x["event"]=="failed"]
        need(failures==([500]*72 if name=="format" else []))
    return report,events


def citations(facts,total):
    classes=facts["title_flow"]
    excluded=facts["source_flow"]
    flags=facts["title_flags"]
    need(sum(classes.values())==total["bibliography"])
    need(set(classes)=={"prior","source","shared","retained"})
    need(classes["shared"]<=flags["shared"] and classes["source"]<=flags["source"])
    need(sum(excluded.values())==total["positions"] and excluded["retained"]==facts["selected"])
    need(total["positions"]-total["states"]["parsed"]==excluded["not_parsed"])
    need(excluded["short"]+excluded["no_link"]+excluded["retained"]==total["states"]["parsed"])
    need(facts["source_flags"]["no_link"]>=excluded["no_link"])
    return classes["retained"],excluded["retained"]


def allocation(d,m):
    required=Counter()
    for role in ("audit","delay","held"):
        need(d[role+"_reviews"]>=d[role+"_prior"]>=0)
        required["selected"]+=d[role+"_reviews"]
        required["prior"]+=d[role+"_prior"]
        required["contexts"]+=d[role+"_contexts"]
    need(d["selected"]==required["selected"]+d["leftover"])
    need(d["audit_contexts"]==d["histories"]*7 and d["delay_contexts"]==d["histories"]*5)
    need(d["evaluation"]==d["held_reviews"]==len(m["journal"])==len(m["quota"]))
    need(all(n in (1,2,3,4) for n in m["quota"]) and sum(m["quota"])==d["held_contexts"])
    need(all(t in (0,1) for t in m["journal"]) and sum(m["journal"])==d["held_prior"])
    need(len(m["audit"])==len(m["delay"])==len(m["history"])==d["histories"])
    need(sum(m["audit"])==d["audit_prior"] and sum(m["delay"])==d["delay_prior"])
    need(m["history"]==[int(a+b>0) for a,b in zip(m["audit"],m["delay"],strict=True)])
    need(m["donor_delay"]==[int(t>0) for t in m["delay"][1:]+m["delay"][:1]])
    required["prior_histories"]=sum(m["history"])
    required["unflagged_journals"]=m["journal"].count(0)
    required["unflagged_questions"]=sum(v for t,v in zip(m["journal"],m["quota"],strict=True) if t==0)
    required["crosses"]=d["histories"]*d["evaluation"]
    required["histories"]=d["histories"]
    required["journals"]=d["evaluation"]
    required["held"]=d["held_contexts"]
    return required


def check():
    public={}
    requests=Counter()
    for name in COLLECTIONS:
        public[name],events=inventory(name)
        requests.update(events)
    need((requests["start"],requests["received"],requests["failed"])==(561,489,72))
    cal,frame=public["calendar"],public["frame"]
    need(sum(cal["counts"].values())==frame["positions"]==4618)
    need(sum(frame["by_year"][str(y)]["any_prior"] for y in (2023,2024,2025))==3539)
    earlier=public["abstracts"]
    need(earlier["distinct"]==37286 and not earlier["complete"])
    need([x["same"] for x in earlier["periods"]]==[True,False,False])
    initial=public["admission"]
    final=public["corpus"]["total"]
    need(initial["positions"]==sum(public["scope"]["counts"][g] for g in TOPICS))
    need(initial["candidate"]==sum(initial["groups"][g]["flow"]["candidate"] for g in TOPICS))
    trials=sum(public[f]["total"]["requested"] for f in ("format","edition"))
    need(initial["candidate"]-trials==final["positions"]==445)
    need(initial["components"]-trials==171)
    need(public["corpus"]["returned"]==final["positions"] and sum(final["states"].values())==445)
    for k in ("positions","bibliography","links"):
        need(sum(public["corpus"]["groups"][g][k] for g in TOPICS)==final[k])
    exclusions=json.loads(data("exclusions.json"))
    facts=exclusions["summary"]
    need(exclusions["corpus"]==hash_of("corpus.json"))
    titles,articles=citations(facts,final)
    counts=exclusions["capacity"]["by_group"]
    for k in ("reviews","contexts","references","prior_authors"):
        need(sum(counts[g][k] for g in TOPICS)==counts["all"][k])
    need(sum(counts[g]["components"] for g in TOPICS)-exclusions["capacity"]["mixed"]==facts["venues"])
    need(articles==counts["all"]["reviews"] and titles>=counts["all"]["references"])
    placement=json.loads(data("placement.json"))
    need(placement["eligibility"]==hash_of("exclusions.json"))
    selected=placement["summary"]
    need(selected["available"]==articles and selected["components"]==facts["venues"])
    need(selected["selected"]==sum(selected["strata"][g]["selected"] for g in TOPICS))
    flags=json.loads(data("overlap.json"))["flags"]
    summary=Counter()
    for g in TOPICS:
        summary.update(allocation(selected["strata"][g],flags[g]))
    need(summary["selected"]==selected["used"]==106)
    receipt=json.loads(data("support.lock"))
    need(receipt["payload"]==hash_of("questions_support.json") and receipt["stage"]=="support")
    need(receipt["questions"]==summary["contexts"]-summary["held"]==216)
    need(receipt["reviews"]==summary["selected"]-summary["journals"]==70)
    need(summary==dict(selected=106,prior=26,contexts=325,prior_histories=13,
                       unflagged_journals=30,unflagged_questions=93,crosses=328,histories=18,journals=36,held=109))
    return summary


if __name__=="__main__":
    need(len(sys.argv)==1)
    print("public counts",dict(check()))
