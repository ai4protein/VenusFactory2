"""Unlabelled inventory using all identifier sources, including unused publications."""
from collections import Counter
import json
import sys

import era_census as frame
import refit as f
from refit import digest,require

LIVE = f.HERE.parent/"live-revision"
sys.path.insert(0,str(LIVE))


def prior():
    import lag_eligibility
    import lag_collect
    import history
    from reader import wire
    for name in ("prior_domains","lag_log","lag_collection","lag_population"):
        require((LIVE/(name+".json")).is_file(), "required public controls missing")
    (old,probes,earlier),surveys,early = lag_eligibility.reference()
    require(f.read(LIVE/"prior_domains.json")==wire(early) and
            history.summary(old)==early["history"],"prehistory")
    rows,receipt = lag_collect.collect(False)
    require(f.read(LIVE/"lag_collection.json")==wire(receipt) and
            len(rows)==receipt["count"], "2022 history")
    last = set()
    for r in rows:
        last.update([r["number"],*r["links"],*r["others"]])
    eligible = digest((lag_collect.frame.PRIVATE/"eligible.json").read_bytes())
    require(eligible==json.loads(f.read(LIVE/"lag_population.json"))["eligible"], "article subset")
    catalog = f.HERE.parent/"catalogue-study"/"coverage.json"
    require(json.loads(f.read(catalog))["cohort"]==eligible,"catalogue study changed")
    prior_info = dict(history=digest(wire(early)),previous=early["history"]["identifiers"],
                      families=len(earlier.numbers),roster=len(rows),roster_with_links=len(last),
                      roster_source=receipt["projections"],probes=len(probes),
                      probe_hash=digest(wire(sorted(probes))),catalogue=eligible)
    aliases = set(old[1])
    aliases.update(bytes.fromhex(v) for v in earlier.titles)
    aliases.update(bytes.fromhex(r["title"]) for r in rows if r["title"])
    dois = old[2] | set(earlier.dois) | {r["doi"] for r in rows if r["doi"]}
    return (old[0],earlier.numbers,last,probes),prior_info,dict(
        titles=aliases,dois=dois,excluded=old[3],trained=old[4],
        others=set().union(*surveys.values(),earlier.eligible_venues,earlier.excluded_venues,
                           {r["venue"] for r in rows if r["venue"]}))


def audit(annual,inputs):
    require(set(annual)==set(frame.YEARS), "coverage")
    freq = Counter(k for ids in annual.values() for k in ids)
    blocked,families,recent,probes = inputs
    output = {}
    for y,keys in annual.items():
        require(len(keys)==len(set(keys)),"yearly duplicates")
        reasons = Counter()
        possible = []
        for k in keys:
            if freq[k]>1:
                why = "multiple"
            elif k in blocked:
                why = "prior"
            elif k in families:
                why = "version"
            elif k in recent:
                why = "lag"
            elif digest(k.encode()) in probes:
                why = "probe"
            else:
                why = "candidate"
                possible.append(k)
            reasons[why] += 1
        output[str(y)] = dict(flow=dict(reasons),total=len(keys),candidates=len(possible),
                              hash=digest(frame.wire(sorted(possible,key=int))))
    totals = [sum(output[str(y)]["candidates"] for y in range(t,t+5)) for t in (1980,1985)]
    return dict(by_year=output,period_counts=totals,minimum=2880,above_count=min(totals)>=2880)


def inventory():
    annual,report = frame.census()
    require(frame.wire(report)==f.read(f.HERE/"era_census.json"),"changed frame")
    inputs,notes,extra = prior()
    notes.update(aliases=len(extra["titles"]),doi_count=len(extra["dois"]),
                 excluded_journals=len(extra["excluded"]),training_journals=len(extra["trained"]),
                 additional_journals=len(extra["others"]))
    return dict(census=digest(frame.wire(report)),history=notes,**audit(annual,inputs))


if __name__=="__main__":
    info = inventory()
    frame.store(f.HERE/"era_screen.json",info)
    print("screen",info["period_counts"],info["above_count"])
    for year,val in info["by_year"].items():
        print(year,val["flow"])
