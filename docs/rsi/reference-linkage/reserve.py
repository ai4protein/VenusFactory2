"""Reserve singleton journals for structural checks before any full-text request."""
from collections import Counter
import json
import re
import sys

import admission as a
import catalogue as c
import reading
from catalogue import HERE, PRIVATE, need, new, read, sha, pack

ADMISSION = "2ba9e7b6bcd71c46136bc43f3776608c1873c62c71ce7fd5beef7dc606640373"
SALT = "reference-format-2026-1"
GROUPS = ("proteomics","classes")
N = 12
SOURCE = ("FORMAT.md","reserve.py","trial_format.py","reading.py","test_reading.py","test_reserve.py",
          "catalogue.py","admission.json","admission.py","scope.py","frame.py","abstracts.py")
LOCK = HERE/"reservation.lock"
ROSTER = PRIVATE/"reservation.json"
FOLDER = PRIVATE/"format"
TRACE = HERE/"format.jsonl"
REPORT = HERE/"format.json"


def order(row):
    return sha(pack([SALT,row["stratum"],row["cluster"]]))


def choose(pool,n=N):
    groups=Counter(r["cluster"] for r in pool)
    result=[]
    stats={}
    for p in GROUPS:
        eligible=sorted((r for r in pool if r["stratum"]==p and groups[r["cluster"]]==1),key=order)
        need(len(eligible)>=n)
        result.extend(eligible[:n])
        stats[p]=dict(available=len(eligible),reserved=n)
    need(len({r["cluster"] for r in result})==len(result)==n*len(GROUPS))
    need(len({r["i"] for r in result})==len({r["c"] for r in result})==len(result))
    return result,stats


def address(row):
    need(re.fullmatch("PMC[1-9][0-9]+",row["c"]))
    return row["c"]+"/fullTextXML"


def inputs():
    need(sha(read(a.REPORT))=="37548d81b526fd3be3fb21206b41bc89683cd278ea5f1f286cf53c2e5d5b0025")
    return dict(files=c.hashes(SOURCE),parser=sha(read(a.PRIOR/"markup.py")),source=c.API,
                attribution=reading.PUBLIC,admission=ADMISSION,salt=SALT)


def plan(build=False):
    if build:
        need(not any(f.exists() for f in (LOCK,ROSTER,FOLDER,TRACE,REPORT)))
    pool=a.verify(ADMISSION)
    selected,stats=choose(pool)
    method=inputs()
    method.update(series=stats,slots=len(selected),roster=sha(pack(selected)),
                  requests=sha(pack([c.API+address(r) for r in selected])))
    if build:
        new(ROSTER,selected)
        new(LOCK,method)
    need(read(ROSTER)==pack(selected) and read(LOCK)==pack(method))
    print("reserved",stats,"plan",sha(read(LOCK)))
    return pool,selected


def frozen(pin):
    required=inputs()
    need(sha(read(LOCK))==pin)
    doc=json.loads(read(LOCK))
    need(all(doc[k]==v for k,v in required.items()))
    data=read(ROSTER)
    rows=json.loads(data)
    need(doc["roster"]==sha(data) and data==pack(rows))
    need(len(rows)==doc["slots"]==N*len(GROUPS))
    need(doc["requests"]==sha(pack([c.API+address(r) for r in rows])))
    return rows


if __name__=="__main__":
    if sys.argv[1:]==["--plan"]:
        plan(True)
    else:
        need(len(sys.argv)==3 and sys.argv[1]=="--verify")
        need(frozen(sys.argv[2])==plan()[1])
