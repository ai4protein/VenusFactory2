"""Commit a single placement of unseen review journals, then draw the two question seeds."""
import json
import os
from pathlib import Path
import sys

import catalogue as c
import metadata_only as earlier
import placement as p
from catalogue import HERE, PRIVATE, need, new, pack, read, sha

EARLIER="6544348b4458aa47ff941aa2dbf49c5043593e45bb764a0a9425d7a341ad1cbc"
PLAN=HERE/"placement.lock"
REPORT=HERE/"placement.json"
ROSTER=PRIVATE/"placement.json"
DRAWS=PRIVATE/"draws"
DRAW_LOCK=HERE/"draws.lock"
STAGES=("support","endpoint")
FILES=("PLACEMENT.md","placement.py","test_placement.py","place_reviews.py","test_place_reviews.py",
       "exclusions.lock","exclusions.py","metadata_only.py","corpus.lock","edition.lock","catalogue.py")


def method():
    need(read(earlier.LOCK)==pack(earlier.method()) and sha(read(earlier.LOCK))==EARLIER)
    return dict(earlier=EARLIER,salt=p.SALT,roles=list(p.ROLES),width=list(p.WIDTH),
                strata=list(p.GROUPS),cap=p.LIMIT,endpoint=p.ENDPOINT,files=c.hashes(FILES))


def before(pin):
    need(sha(read(PLAN))==pin and read(PLAN)==pack(method()))


def reserve(pin,build=False):
    before(pin)
    items=earlier.checked(EARLIER)
    schedule,facts=p.allocate(items)
    data=dict(plan=pin,eligibility=sha(read(earlier.REPORT)),summary=facts)
    if build:
        need(not REPORT.exists() and not ROSTER.exists())
        new(ROSTER,schedule)
        new(REPORT,data)
    need(pack(schedule)==read(ROSTER) and read(REPORT)==pack(data))
    print("placement",facts,"report",sha(read(REPORT)))
    return schedule,facts


def open_schedule(pin):
    before(pin)
    report=json.loads(read(REPORT))
    need(report["plan"]==pin and report["summary"]["ready"] is True)
    need(report["eligibility"]==sha(read(earlier.REPORT)))
    raw=read(ROSTER)
    need(sha(raw)==report["summary"]["allocation"])
    return json.loads(raw)


def seed_file(stage):
    need(stage in STAGES)
    return DRAWS/(stage+".bin")


def seed(stage,pin):
    data=read(seed_file(stage))
    need(len(data)==32 and sha(data)==pin)
    return data


def draw(plan,create=False):
    open_schedule(plan)
    if create:
        need(not DRAW_LOCK.exists() and not DRAWS.exists() and DRAWS.resolve()==DRAWS)
        DRAWS.mkdir()
        for stage in STAGES:
            with seed_file(stage).open("xb") as f:
                need(f.write(os.urandom(32))==32)
    need(set(DRAWS.iterdir())=={seed_file(k) for k in STAGES})
    pins={k:sha(read(seed_file(k))) for k in STAGES}
    need(len({seed(k,v) for k,v in pins.items()})==len(STAGES))
    obj=dict(plan=plan,placement=sha(read(REPORT)),seeds=pins)
    if create:
        new(DRAW_LOCK,obj)
    need(read(DRAW_LOCK)==pack(obj))
    print("two independent draws",sha(read(DRAW_LOCK)))


def main(args):
    earlier.protection()
    if args==["--plan"]:
        need(not any(p.exists() for p in (REPORT,ROSTER,DRAW_LOCK,DRAWS)))
        new(PLAN,method())
        print("plan",sha(read(PLAN)))
    else:
        need(len(args)==2)
        if args[0] in ("--reserve","--verify"):
            reserve(args[1],args[0]=="--reserve")
        elif args[0] in ("--draw","--check-draw"):
            draw(args[1],args[0]=="--draw")
        else:
            raise ValueError("mode")


if __name__=="__main__":
    main(sys.argv[1:])
