"""Determine whether journal groups fit, without constructing article outcomes."""
from collections import Counter
import json

import era_census as census
import era_metadata as acquisition
import era_screen
import test_verify_era as other
import refit as f
from refit import require,digest

TIERS = ("eligible","untrained","unseen")


def exclude(row,year,reason,extra,probes,titles,dois):
    if reason:
        return reason
    title,aliases = row["title"],row["doi"]
    if not row["literal"] or not title:
        return "title"
    if bytes.fromhex(title) in extra["titles"] or title in probes:
        return "prior_title"
    if probes.intersection(aliases) or extra["dois"].intersection(aliases):
        return "prior_doi"
    if titles[title]>1:
        return "duplicate_title"
    if any(dois[key]>1 for key in aliases):
        return "duplicate_doi"
    if not row["manual"]:
        return "indexing"
    if not year<=row["completion"]<=year+2:
        return "completion"
    if not row["journal"]:
        return "journal"
    if row["journal"] in extra["excluded"]:
        return "excluded_journal"
    if not row["complete"] or row["topics"]<2:
        return "headings"
    return "included"


def capacity(journals):
    return dict(total_journals=len(journals),papers=sum(journals.values()),
                large_journals=sum(n>=24 for n in journals.values()),
                blocks=sum(n//24 for n in journals.values()),
                small_papers=sum(n for n in journals.values() if n<24))


def classify(years,rows,inputs,extra):
    freq = Counter(k for ids in years.values() for k in ids)
    records = {r["paper"]:r for r in rows}
    require(set(freq)==records.keys() and len(rows)==len(records),"matching records")
    titles = Counter(r["title"] for r in rows if r["title"])
    dois = Counter(k for r in rows for k in r["doi"])
    historical,versions,recent,probes = inputs
    counts = [Counter(),Counter()]
    journals = [Counter(),Counter()]
    for year,numbers in sorted(years.items()):
        idx = int(year>=1985)
        for k in numbers:
            previous = ("multiple" if freq[k]>1 else "prior" if k in historical else
                        "version" if k in versions else "lag" if k in recent else
                        "probe" if digest(k.encode()) in probes else "")
            reason = exclude(records[k],year,previous,extra,probes,titles,dois)
            counts[idx][reason] += 1
            if reason=="included":
                journals[idx][records[k]["journal"]] += 1
    both = set(journals[0]) & set(journals[1])
    cohorts = []
    for i,all_keys in enumerate(journals):
        require(all_keys.total()==counts[i]["included"],"inclusion counts")
        tiers,baseline = {},{}
        for name in TIERS:
            keys = {k:n for k,n in all_keys.items() if (name=="eligible" or k not in extra["trained"]) and
                    (name!="unseen" or k not in extra["others"])}
            baseline[name] = capacity(keys)
            tiers[name] = capacity({k:n for k,n in keys.items() if k not in both})
        cohorts.append(dict(from_year=1980+5*i,flow=dict(counts[i]),
                            before=baseline,overlap_papers=sum(all_keys[k] for k in both),
                            tiers=tiers))
    return dict(periods=cohorts,shared_journals=len(both),
                sufficient=all(p["tiers"]["unseen"]["large_journals"]>=120 and
                               p["tiers"]["unseen"]["small_papers"]>=2500 for p in cohorts))


def compare(result,comparison,screen):
    require(result["shared_journals"]==comparison["shared_journals"] and
            result["sufficient"] is comparison["proceed"],"inventory agreement")
    for i,(p,q) in enumerate(zip(result["periods"],comparison["periods"],strict=True)):
        year = p["from_year"]
        require(q["period"]==f"{year}-{year+4}" and q["candidates"]==screen["period_counts"][i]
                and q["removed_papers"]==p["overlap_papers"],"period agreement")
        for ours,theirs in (("before","before"),("tiers","after")):
            for name,tier in zip(TIERS,("weak","untrained","primary"),strict=True):
                u,v = p[ours][name],q[theirs][tier]
                require(u==dict(total_journals=v["journals"],large_journals=v["evaluation"],
                                papers=v["papers"],blocks=v["blocks"],small_papers=v["training"]),
                        "stratum mismatch")


def run():
    years,rows,request = acquisition.collect(False)
    require(f.read(f.HERE/"era_receipts.json")==census.wire(request),"receipt digest")
    prior,info,extra = era_screen.prior()
    record = json.loads(f.read(f.HERE/"era_screen.json"))
    require(all(record["history"][k]==v for k,v in info.items()),"source check")
    require(all(record[k]==v for k,v in era_screen.audit(years,prior).items()), "prior inventory")
    result = classify(years,rows,prior,extra)
    check = other.audit(years,rows,prior,extra)
    compare(result,check,record)
    return dict(receipts=digest(census.wire(request)),**result)


if __name__=="__main__":
    result = run()
    census.store(f.HERE/"era_capacity.json",result)
    print(result)
