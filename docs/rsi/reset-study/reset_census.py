"""Count eligible journals without reading any sealed outcome file."""
from collections import Counter, defaultdict
import json

from frame import CACHE, HERE, YEARS, require, source
from past import exclusions, enroll
import eligibility
import reset_projection as p
from screen_venues import classify
from census_check import verify_population


def receipts(folder):
    completed = {}
    failed = Counter()
    pending = set()
    for line in (folder/"metadata.jsonl").read_bytes().splitlines():
        entry = json.loads(line)
        if entry["endpoint"]=="esearch":
            continue
        require(entry["endpoint"]=="efetch","unknown endpoint")
        key = entry["request"]
        require(key not in completed,"duplicate retrieval")
        if "projected" not in entry:
            failed[entry.get("error","interrupted")] += 1
            pending.add(key)
        else:
            completed[key] = entry["projected"]
            pending.discard(key)
    require(not pending,"failed retrieval without recovery")
    return completed,failed


def rows(folder,years):
    completed,_ = receipts(folder)
    for y,ids in years.items():
        manifest = source.read(folder/f"{y}-pages.json")
        for name,group in p.batches(y,ids):
            blob = (folder/"receipts"/name).read_bytes()
            require(p.digest(blob)==manifest.pop(name),"page receipt")
            ticket = json.loads(blob)
            request = p.digest(p.frame.query("efetch",p.params(group)).encode())
            require(request==ticket["request"] and completed.pop(request,None)==ticket["projected"],
                    "unmatched page")
            raw = (folder/"inputs"/name).read_bytes()
            require(p.digest(raw)==ticket["inputs"],"page fingerprint")
            articles = json.loads(raw)
            require([a["id"] for a in articles]==group,"identifier mismatch")
            for i,a in enumerate(articles):
                yield y,dict(a,index=[name,i])
        require(not manifest,"extraneous page")
    require(not completed,"unexpected retrieval")


def capacity(journals, trained):
    eligible = {j for j,n in journals.items() if n>=24}
    training = sum(n for n in journals.values() if n<24)
    return dict(journals=len(journals),capable=len(eligible),train=training,
                eligible=len(eligible)>=564 and training>=2500,fresh_capable=len(eligible-trained),
                blocks=sum(n//24 for n in journals.values()))


def survey():
    prior = exclusions()
    bound,years = eligibility.reconcile(prior)
    require(bound==source.read(HERE/"identifiers.json") and bound["proceed"],"identifier gate")
    def stream():
        return rows(CACHE,years)
    counts = [Counter() for _ in range(3)]
    for _,r in stream():
        counts[0][r["id"]] += 1
        if r["title"]:
            counts[1][r["title"]] += 1
        counts[2].update(r["doi"])
    require(sum(counts[0].values())==bound["annual"] and len(counts[0])==bound["unique"],
            "unexpected raw coverage")
    flow = {y:Counter() for y in YEARS}
    missing = Counter()
    journals = Counter()
    strata = defaultdict(Counter)
    keep = {y:set() for y in YEARS}
    for y,r in stream():
        category = classify(r,y,prior,counts)
        flow[y][category] += 1
        missing[y] += int(not r["doi"])
        if category!="included":
            continue
        key = r["journal"]
        journals[key] += 1
        strata[1990+6*((y-1990)//6)][key] += 1
        keep[y].add(r["id"])
    result = capacity(journals,prior[4])
    require(not prior[3].intersection(journals),"prior venue")
    require(verify_population(stream,prior,keep)==result,"independent count mismatch")
    yearly = {}
    for y in YEARS:
        require(flow[y].total()==len(years[y]) and flow[y]["included"]==len(keep[y]),"year")
        yearly[str(y)] = dict(exclusions=flow[y],missing_doi=missing[y],
                              roster=enroll.hashes(keep[y]),
                              manifest=p.digest((CACHE/f"{y}-pages.json").read_bytes()))
    eras = {}
    for start in (1990,1996,2002):
        data = strata[start]
        eras[str(start)] = dict(papers=data.total(),journals=len(data),
                               previously_fitted=len(set(data)&prior[4]),
                               fitted_papers=sum(n for j,n in data.items() if j in prior[4]),
                               full_period_capable=sum(journals[j]>=24 for j in data))
    complete,failed = receipts(CACHE)
    return dict(identifiers=p.digest(source.encoded(bound)),years=yearly,eras=eras,
                receipts=dict(success=len(complete),failed=failed),papers=journals.total(),
                previously_fitted=len(set(journals)&prior[4]),capacity=result,
                journal_period_masks=dict(Counter(
                    "".join("1" if j in strata[start] else "0" for start in (1990,1996,2002))
                    for j in journals if journals[j]>=24)))


if __name__=="__main__":
    summary = survey()
    source.save(CACHE/"inventory.json",source.encoded(summary))
    print(json.dumps({k:v for k,v in summary.items() if k!="years"},indent=2,sort_keys=True))
