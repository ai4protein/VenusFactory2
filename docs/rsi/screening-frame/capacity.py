"""Journal-level precision scenarios for the fixed blind frame."""
from collections import Counter
import json
import sys

from precision import plan
from supplement import HERE, digest, need, pack, save
from verify_capacity import verify


def can_form(series, third):
    """Finish each segment as early as possible without splitting a year."""
    n = count = 0
    for _, available in series:
        n += available
        if n >= third:
            count += 1
            if count == 3:
                return True
            n = 0
    return False


def capacity(series):
    if len(series) < 3:
        return 0
    low, high = 0, sum(n for _, n in series)//3+1
    while low+1 < high:
        mid = (low+high)//2
        if can_form(series, mid):
            low = mid
        else:
            high = mid
    return 3*low


def scenario(groups):
    sizes = []
    chronological = []
    years = Counter()
    for series in groups:
        need(series and all(type(year) is int and 1800 <= year <= 2026
                            and type(n) is int and n > 0 for year,n in series))
        need(list(dict(series)) == sorted(y for y,n in series))
        years.update(dict(series))
        sizes.append(sum(n for y,n in series))
        chronological.append(capacity(series))
    by_year = [[year,years[year]] for year in sorted(years)]
    return dict(journals=len(groups), papers=sum(sizes), years=by_year,
                largest=max(sizes,default=0), across_years=sum(x>0 for x in chronological),
                regular=plan(sizes), strict=plan([x for x in chronological if x]))


def audit(out, source, groups):
    need(out["screened"] == source["unique"] == 65535)
    need(source["data_rows"] == source["unique"] + source["invalid"] + source["duplicate_rows"])
    need(source["stated"] == 89884 and out["groups_pin"] == digest(pack(groups)))
    need(out["queried"] == out["screened"] - out["prior_match"])
    need(out["returned"] + out["excluded"].get("absent",0) == out["queried"])
    need(out["queried"] == out["kept"] + sum(out["excluded"].values()))
    need(0 <= out["missing_doi"] <= out["kept"])
    need(set(groups) == set(out["fingerprints"]) ==
         {"fit","development","calibration","evaluation"})
    need(len(set(out["fingerprints"].values())) == 4)


def ledger(out):
    # Count complete successful public queries once. Preserve failed attempts.
    log = [json.loads(line) for line in (HERE/"retrieval.jsonl").read_bytes().splitlines()]
    need(log[-1].get("stage") == "complete" and log[-1]["groups_pin"] == out["groups_pin"])
    queries = [r for r in log if r.get("stage")=="metadata"]
    valid = {row["batch"]:row for row in queries if row["state"]=="ok"}
    advances = {r["batch"]:r["response"] for r in log if r.get("stage")=="progress"}
    need(set(valid) == set(advances) and set(valid) == set(range(len(valid))))
    for row in log:
        if row.get("stage") == "resume":
            need(row["response"] == advances[row["batch"]])
    need(sum(r["requested"] for r in valid.values()) == out["queried"])
    need(sum(r["returned"] for r in valid.values()) == out["returned"])
    return dict(attempts=len(queries), batches=len(valid),
                failed=sum(q["state"]!="ok" for q in queries),
                resumed=sum(r.get("stage")=="resume" for r in log),
                received=sum(r.get("state")=="received" for r in log),
                attempts_pin=digest(pack(log)), progress_pin=digest(pack(advances)))


def load(name):
    return json.loads((HERE/name).read_bytes())


def main(create=False):
    out, source = load("flow.json"), load("roster.json")
    groups = load("groups.json")
    audit(out, source, groups)
    accounting = ledger(out)
    result = {k:scenario(v) for k,v in groups.items()}
    verify(groups, result)
    need(sum(s["papers"] for s in result.values()) == out["kept"])
    print(accounting)
    for key, part in result.items():
        print(key, part["papers"], part["journals"], part["largest"],
              [[k, part["regular"][k]["units"], part["strict"][k]["units"]]
               for k in ("24","48","96","192")])
    report = dict(partitions=result, accounting=accounting)
    if create:
        save(HERE/"capacity.json", report)
    need((HERE/"capacity.json").read_bytes()==pack(report))
    print(digest(pack(report)))


if __name__ == "__main__":
    need(sys.argv[1:] in ([], ["--create"]))
    main(bool(sys.argv[1:]))
