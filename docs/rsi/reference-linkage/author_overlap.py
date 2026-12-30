"""Describe earlier author matches by anonymous journal and history, before projection."""
import json
import sys

import catalogue as c
import place_reviews as build
from catalogue import HERE, need, read, new, sha, pack

PIN="922c467993afb0724daf5afcb92b6900d051f9cfd06ef91e9790ca830d11db69"
ALLOCATION="643bdd0b70d826ad459c5412bd6cbac2feac9017ee804cea910e018521d3c6c0"
REPORT=HERE/"overlap.json"
DRAW="e15dd886104cc5092601529e2c3ed74cb0c867e61e341a299e9630671f08daf1"
FILES=("OVERLAP.md","author_overlap.py","test_author_overlap.py","placement.json","placement.lock",
       "exclusions.json","exclusions.lock","draws.lock","projection.lock","ANALYSIS.md")


def coverage(schedule,roster,summary):
    flags={r["slot"]:r["history"] for r in roster}
    need(len(flags)==len(roster) and set(schedule)==set(build.p.GROUPS))
    out={}
    for g,entries in schedule.items():
        def matched(parts):
            return sum(int(flags[k]) for k,n in parts)
        journal=[int(flags[k]) for k,n in entries["held"]]
        quota=[n for k,n in entries["held"]]
        audit=[matched(r["audit"]) for r in entries["histories"]]
        delay=[matched(r["delay"]) for r in entries["histories"]]
        seen=[int(x+y>0) for x,y in zip(audit,delay,strict=True)]
        next_seen=[int(y>0) for y in delay[1:]+delay[:1]]
        d=dict(journal=journal,quota=quota,audit=audit,delay=delay,history=seen,donor_delay=next_seen)
        validate(d,summary["strata"][g])
        out[g]=d
    return out


def validate(d,info):
    need(set(d)=={"journal","quota","audit","delay","history","donor_delay"})
    for key,values in d.items():
        need(type(values) is list and len(values)==info["evaluation" if key in ("journal","quota") else "histories"])
        need(all(type(x) is int and 0<=x<=7 for x in values))
    need(all(x in (0,1) for x in d["journal"]) and all(1<=x<=4 for x in d["quota"]))
    need(sum(d["journal"])==info["held_prior"] and sum(d["quota"])==info["held_contexts"])
    need(sum(d["audit"])==info["audit_prior"] and sum(d["delay"])==info["delay_prior"])
    need(all(x<=5 for x in d["delay"]))
    need(d["history"]==[int(a+b>0) for a,b in zip(d["audit"],d["delay"],strict=True)])
    need(d["donor_delay"]==[int(v>0) for v in d["delay"][1:]+d["delay"][:1]])


def method():
    need(sha(read(build.REPORT))==ALLOCATION and sha(read(build.DRAW_LOCK))==DRAW)
    return dict(files=c.hashes(FILES),placement=PIN,draw=DRAW)


def check():
    obj=json.loads(read(REPORT))
    need(set(obj)=={"method","flags"} and obj["method"]==method())
    need(set(obj["flags"])==set(build.p.GROUPS))
    stats=json.loads(read(build.REPORT))["summary"]["strata"]
    for g,d in obj["flags"].items():
        validate(d,stats[g])
    return obj["flags"]


def main(args):
    need(args in (["--build"],["--verify"]))
    build.earlier.protection()
    rows=build.earlier.checked(build.EARLIER)
    schedule=build.open_schedule(PIN)
    summary=json.loads(read(build.REPORT))["summary"]
    flags=coverage(schedule,rows,summary)
    data=dict(method=method(),flags=flags)
    if args==["--build"]:
        need(not (HERE/"support.lock").exists() and not (HERE/"endpoint.lock").exists())
        new(REPORT,data)
    need(read(REPORT)==pack(data) and check()==flags)
    for g,d in flags.items():
        print(g,"histories without flagged reviews",d["history"].count(0),
              "and no flagged donor",sum(not (a or b) for a,b in zip(d["history"],d["donor_delay"],strict=True)),
              "unflagged journals",d["journal"].count(0),
              "unflagged questions",sum(v for f,v in zip(d["journal"],d["quota"],strict=True) if not f))
    print("overlap",sha(read(REPORT)))


if __name__=="__main__":
    main(sys.argv[1:])
