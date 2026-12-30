"""Resolve article-level overlap before accessing any word equality classes."""
from collections import Counter
import contextlib
import io
import json
import sys

import admission
import catalogue as c
import corpus
import exclusions as ex
import identity_scan as scan
from catalogue import HERE, PRIVATE, need, new, pack, read, sha

CORPUS="abbe7bc971cba64aeedbc9d118f67fea39f159abef27268dbc26a05d988bfa3b"
LOCK=HERE/"exclusions.lock"
REPORT=HERE/"exclusions.json"
ROSTER=PRIVATE/"eligible.json"
FILES=("identity_scan.json","identity_scan.lock","identity_scan.py","corpus.lock","corpus.py",
       "coding.py","reading.py","EXCLUSIONS.md","exclusions.py","test_exclusions.py",
       "metadata_only.py","test_metadata_only.py","frame.py","admission.py","catalogue.py")
MINIMUM=(1,2,3,4,5,6,7,8,10,12,17,24)


def method():
    need(sha(read(corpus.LOCK))==CORPUS)
    need(sha(read(scan.REPORT))=="85b2e4fb62275b1eccca156e94bb6cebfd7a8871d6faaf1722e6dfe4df29dc8d")
    return dict(files=c.hashes(FILES),source=CORPUS,thresholds=list(MINIMUM),
                title=list(ex.TARGET_ORDER),review=list(ex.SOURCE_ORDER))


def protection():
    scan.protect()
    try:
        with (corpus.WORDS/".denied").open("rb"):
            pass
    except PermissionError:
        return
    raise ValueError("word files not protected")


def capacity(eligible):
    result={}
    memberships=Counter()
    for group in ("proteomics","classes","all"):
        view=[r for r in eligible if r["group"]==group or group=="all"]
        entries=Counter(r["venue"] for r in view)
        if group!="all":
            memberships.update(set(entries))
        result[group]=dict(reviews=len(view),components=len(entries),
                           references=sum(len(x["titles"]) for x in view),
                           contexts=sum(len(x["contexts"]) for x in view),
                           prior_authors=sum(x["history"] for x in view),
                           components_by_minimum={str(k):len({x["venue"] for x in view if len(x["contexts"])>=k})
                                                  for k in MINIMUM})
    need(len(memberships)==result["all"]["components"])
    return dict(by_group=result,mixed=sum(v>1 for v in memberships.values()))


def load_inputs():
    with contextlib.redirect_stdout(io.StringIO()):
        candidates,old,aliases,names=scan.eligible()
        all_sources=admission.load(scan.reserve.ADMISSION)
        rows,records=corpus.verify(CORPUS,full=False)
    need({r["i"] for r in rows}<={r["i"] for r in candidates}<={r["i"] for r in all_sources})
    need(len(all_sources)==542)
    return rows,[z["item"] for z in records],(old,aliases,names),all_sources


def replay(pin,build):
    need(sha(read(LOCK))==pin and read(LOCK)==pack(method()))
    if build:
        need(not REPORT.exists() and not ROSTER.exists())
    rows,data,prior,all_sources=load_inputs()
    historical,authors=ex.history(data,rows)
    eligible,stats=ex.filter_records(rows,data,historical,authors,prior,all_sources)
    facts=capacity(eligible)
    info=dict(plan=pin,corpus=sha(read(corpus.REPORT)),summary=stats,capacity=facts)
    if build:
        new(ROSTER,eligible)
        new(REPORT,info)
    need(read(ROSTER)==pack(eligible) and read(REPORT)==pack(info))
    print("review flow",dict(stats["source_flow"]))
    print("reference flow",dict(stats["title_flow"]))
    for k,v in facts["by_group"].items():
        print(k,v)
    print("both",facts["mixed"],"report",sha(read(REPORT)))


def checked(pin):
    need(sha(read(LOCK))==pin and read(LOCK)==pack(method()))
    info=json.loads(read(REPORT))
    need(info["plan"]==pin and info["corpus"]==sha(read(corpus.REPORT)))
    raw=read(ROSTER)
    need(sha(raw)==info["summary"]["projection"])
    items=json.loads(raw)
    need(pack(items)==raw and pack(capacity(items))==pack(info["capacity"]))
    return items


if __name__=="__main__":
    protection()
    if sys.argv[1:]==["--plan"]:
        need(not REPORT.exists() and not ROSTER.exists())
        new(LOCK,method())
        print("plan",sha(read(LOCK)))
    else:
        need(len(sys.argv)==3 and sys.argv[1] in ("--scan","--verify"))
        replay(sys.argv[2],sys.argv[1]=="--scan")
