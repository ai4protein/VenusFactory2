"""Bound the number of new articles before any individual lookups."""
from collections import Counter
from hashlib import sha256
import json

import frame
import past
from frame import require, source


def by_year(annual, blocked):
    freq = Counter()
    for keys in annual.values():
        require(len(set(keys))==len(keys), "duplicate within reconciled year")
        freq.update(keys)
    counts = {}
    for year, keys in annual.items():
        old = sum(k in blocked for k in keys)
        shared = sum(k not in blocked and freq[k]>1 for k in keys)
        counts[str(year)] = dict(annual=len(keys),prior=old,repeated=shared,
                                 possible=len(keys)-old-shared,
                                 fingerprint=sha256(source.encoded(keys)).hexdigest())
    possible = sum(v["possible"] for v in counts.values())
    return dict(annual=freq.total(),unique=len(freq),possible=possible,
                year=counts,proceed=possible>=frame.MIN_PAPERS,minimum=frame.MIN_PAPERS)


def reconcile(prior):
    frame.lock()
    failed = frame.verify(frame.CACHE)
    years = {year:frame.annual(frame.CACHE,year) for year in frame.YEARS}
    for y, ids in years.items():
        require(ids==source.read(frame.CACHE/f"{y}-ids.json"),"identifier roster")
    report = dict(plan=frame.PLAN,history=past.fingerprint(prior),failed=failed,
                  **by_year(years,prior[0]))
    return report,years


def frozen():
    report, years = reconcile(past.exclusions())
    require(report==source.read(frame.HERE/"identifiers.json"),"identifier screen changed")
    require(report["proceed"],"insufficient identifiers")
    return years


if __name__=="__main__":
    result,_ = reconcile(past.exclusions())
    source.save(frame.CACHE/"identifiers.json",source.encoded(result))
    print(json.dumps({k:v for k,v in result.items() if k!="year"},sort_keys=True))
