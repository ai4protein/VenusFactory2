"""Measure recoverable links before any agent experiment on the development set."""
from bisect import bisect_right
from collections import Counter
from datetime import date
from hashlib import sha256
from fractions import Fraction as Q
import json

from rank import Index, METHODS, WINDOW
from reader import BASE, PRIVATE, digest, require, save, wire


def cases():
    raw = (PRIVATE/"eligible.json").read_bytes()
    require(digest(raw)==json.loads((BASE/"screen.json").read_bytes())["pairs"],"changed sample")
    return json.loads(raw)


def validate_dates(pairs):
    for row in pairs:
        for key in ("available", "asof"):
            value = row[key]
            require(type(value) is str and date.fromisoformat(value).isoformat()==value,
                    "invalid bibliographic date")
        require(row["year"] in (2019,2020,2021),"unplanned publication cohort")


def ranked(pairs):
    docs = {r["doc"]:tuple(r["tokens"]) for r in pairs}
    require(len(docs)==len(pairs) and len({r["q"] for r in pairs})==len(pairs),"not a matching")
    dates = sorted((r["available"],r["doc"]) for r in pairs)
    days = [d for d,_ in dates]
    idx = Index(docs)
    for row in pairs:
        eligible = {k for _,k in dates[:bisect_right(days,row["asof"])]}
        results = idx.top(tuple(row["query"]), eligible, k=WINDOW+1)
        require(row["doc"] in eligible,"out-of-time target")
        yield row, results, len(eligible)


def evaluate(row, lists, size):
    target = row["doc"]
    summary = dict(candidates=size, lengths={}, tied_first={}, tied_boundary={})
    first = set()
    for name in METHODS:
        raw = lists[name]
        require(len({k for k,_ in raw})==len(raw)<=WINDOW+1,"method list")
        hits = raw[:WINDOW]
        summary["lengths"][name]=len(hits)
        summary["tied_first"][name]=len(raw)>1 and raw[0][1]==raw[1][1]
        summary["tied_boundary"][name]=len(raw)>WINDOW and raw[WINDOW-1][1]==raw[WINDOW][1]
        summary[name] = next((i for i,(k,_) in enumerate(hits,1) if k==target),0)
        if hits:
            first.add(hits[0][0])
    summary.update(first_choices=len(first),any_top=any(summary[m]==1 for m in METHODS),
                   reachable=any(summary[m] for m in METHODS))
    return summary


def group(items):
    per_method = {}
    for k in METHODS:
        ranks = [x[k] for row,x in items]
        hits = [sum(0<r<=cut for r in ranks) for cut in (1,3,10)]
        total = sum((Q(1,r) for r in ranks if 0<r<=10),Q())
        recommended = sum(x["lengths"][k]>0 for _,x in items)
        per_method[k] = dict(top=hits, rr_sum=str(total), mrr10=str(total/len(items)) if items else None,
                             empty=len(items)-recommended, recommended=recommended, wrong=recommended-hits[0],
                             first_ties=sum(x["tied_first"][k] for _,x in items),
                             boundary_ties=sum(x["tied_boundary"][k] for _,x in items))
    n = len(items)
    best_score = max(x["top"][0] for x in per_method.values())
    best = sorted(m for m in METHODS if per_method[m]["top"][0]==best_score)
    upper = sum(x["reachable"] for _,x in items)
    choices = sum(x["any_top"] for _,x in items)
    require(best_score<=choices<=upper<=n,"ceilings")
    available = {}
    for k in best:
        counts = Counter(row["journal"] for row,x in items if x[k]!=1 and x["reachable"])
        available[k] = dict(journals=len(counts), largest=max(counts.values(),default=0))
    return dict(size=n, methods=per_method, best=best, hits=best_score,
                any_first=choices, first_choice_room=choices-best_score,
                outside=n-upper, reranking_room=upper-best_score,
                threshold_possible=n>0 and (upper-best_score)*100>=n,
                recoverable_by_journal=available,
                different_first=sum(x["first_choices"]>1 for _,x in items),
                some_abstained=sum(0<sum(n>0 for n in x["lengths"].values())<len(METHODS)
                                   for _,x in items),
                all_abstained=sum(x["first_choices"]==0 for _,x in items),
                one_candidate=sum(x["candidates"]==1 for _,x in items),
                candidate_total=sum(x["candidates"] for _,x in items))


def analyze(pairs):
    require(pairs,"empty cohort")
    validate_dates(pairs)
    index = {x["doc"]:x["tokens"] for x in pairs}
    # A sorted roster and a prefix length bind each query's complete eligible set.
    roster = sorted((r["available"],r["doc"]) for r in pairs)
    checksum = sha256(wire(roster))
    details, groups = [], {}
    for i,(row,rankings,size) in enumerate(ranked(pairs),1):
        exact = row["query"]==index[row["doc"]]
        checksum.update(wire((row["q"],size,rankings)))
        summary = evaluate(row,rankings,size)
        require(bool(summary["exact"])==exact,"unique title control")
        details.append((row,summary))
        if i%500==0:
            print("Ranked",i,flush=True)
    for name, condition in (
            ("all",lambda r,x:True),("identical",lambda r,x:x["exact"]==1),
            ("changed",lambda r,x:x["exact"]==0),("literal",lambda r,x:r["literal"]),
            ("fresh",lambda r,x:r["fresh"]),("literal_fresh",lambda r,x:r["literal"] and r["fresh"]),
            *((str(y), lambda r,x,y=y:r["year"]==y) for y in (2019,2020,2021))):
        groups[name] = group([(r,x) for r,x in details if condition(r,x)])
    return dict(groups=groups, rankings=checksum.hexdigest(), scores=digest(wire([(r["q"],x) for r,x in details])))


if __name__=="__main__":
    records = cases()
    data = analyze(records)
    data["source"] = digest(wire(records))
    save(BASE/"ceilings.json",data)
    for name, block in data["groups"].items():
        print(name,block["size"],block["hits"],block["best"],block["reranking_room"],
              block["outside"],block["threshold_possible"])
