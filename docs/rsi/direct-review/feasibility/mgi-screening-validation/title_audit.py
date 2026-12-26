"""Offline title availability, exclusions, and G accounting. No predictions."""
from collections import Counter, defaultdict
from pathlib import Path
import json
import sys

from audit import DENOM, roster, read, summary
from title_source import ROOT, PLAN, LOCK, LOG, BANK, receipts, collect, plan, pack, require, store, note, now, digest
from title_history import HISTORY, SOURCES, bio, key, exclusions

REPORT = ROOT/"title_feasibility.json"
TRACE = ROOT/"title_exclusions-private.json"
REASONS = ("not_returned","empty_title","prior_title","within_year","across_years")


def classify(records,titles,history):
    owner = {p:split for split,ids in records.items() for p in ids}
    require(len(owner)==sum(map(len,records.values())) and titles.keys()<=owner.keys(),"Roster conflict")
    names = {p:bio._normal(t) for p,t in titles.items()}
    same = defaultdict(list)
    for p in sorted(owner, key=int):
        if names.get(p):
            same[key(names[p])].append(p)
    hits = defaultdict(list)
    for layer, old in history:
        for k in old & same.keys():
            hits[k].append(layer)
    output = {}
    for p,split in owner.items():
        reason, aliases, matching = [], [], []
        title = names.get(p,"")
        if p not in names:
            reason.append("not_returned")
        elif not title:
            reason.append("empty_title")
        else:
            k = key(title)
            aliases = same[k]
            matching = hits[k]
            if matching:
                reason.append("prior_title")
            if any(q!=p and owner[q]==split for q in aliases):
                reason.append("within_year")
            if any(owner[q]!=split for q in aliases):
                reason.append("across_years")
        output[p] = dict(reasons=reason,prior_sources=matching,
                         first_id=aliases[0] if aliases else None,year=split,
                         normalized_sha256=key(title).hex() if title else None)
    return output


def inventory(records,trace):
    retained, all_g, cohort = set(), set(), {}
    for split in DENOM:
        full, positives, _ = roster(split)
        ids = set(records[split])
        require(ids<=full and not (retained & ids),"Wrong split")
        all_g.update(positives)
        first = Counter()
        any_hit = Counter()
        hits = Counter()
        selected = set()
        fixed_only = set()
        for p in ids:
            row = trace[p]
            reasons = row["reasons"]
            if reasons:
                first[reasons[0]] += 1
                any_hit.update(reasons)
            else:
                selected.add(p)
            hits.update(row["prior_sources"])
            if not set(reasons)-{"prior_title"} and not set(row["prior_sources"]) & set(SOURCES[:3]):
                fixed_only.add(p)
        require(selected<=fixed_only and sum(first.values())+len(selected)==len(ids),"Exclusion accounting")
        codes = {f[1]:f[2] for f in (line.split("\t") for line in read(split+".crosswalk.txt"))}
        by_journal = {}
        for j in sorted(DENOM[split][4]):
            available = {p for p in ids if codes[p]==j}
            by_journal[j] = dict(before=summary(available,positives), retained=summary(available&selected, positives))
        require(sum(x["retained"]["n"] for x in by_journal.values())==len(selected),"Journal accounting")
        cohort[split] = dict(year=DENOM[split][0], before=summary(ids,positives),
                             reasons_first={k:first[k] for k in REASONS},
                             reasons_all={k:any_hit[k] for k in REASONS},
                             any_prior_by_source={k:hits[k] for k in SOURCES},
                             fixed_stack=summary(fixed_only,positives),
                             extra_loss=summary(fixed_only-selected,positives),
                             retained=summary(selected,positives), journals=by_journal,
                             ids_sha256=digest(("\n".join(sorted(selected))+"\n").encode()))
        retained.update(selected)
    require(len(retained)==len({trace[p]["normalized_sha256"] for p in retained}),"Unresolved alias")
    return cohort,summary(retained,all_g)


def audit():
    records,lock = plan()
    require(json.loads(PLAN.read_bytes())["reasons"]==list(REASONS),"Changed order")
    titles = collect()
    trace = classify(records,titles,exclusions())
    cohort,total = inventory(records,trace)
    cached = dict(sorted((p.name,digest(p.read_bytes())) for p in BANK.iterdir()))
    store(TRACE,pack(trace))
    calls = receipts()
    stats = dict(attempts=len(calls),successful=sum(r["phase"]=="success" for r in calls),
                 failed=sum(r["phase"]=="failure" for r in calls),pages=len(cached),
                 requested=len(trace),returned=len(titles))
    report = dict(cohort=cohort,total=total,requests=stats,plan_sha256=lock["sha256"],
                  first_request=min(r["at"] for r in calls),last_request=max(r["finished"] for r in calls),
                  lock_sha256=digest(LOCK.read_bytes()),cached_page_sha256=cached,
                  request_log_sha256=digest(LOG.read_bytes()),history_sha256=digest(HISTORY.read_bytes()),
                  reasons_sha256=digest(TRACE.read_bytes()),source_sha256=digest(Path(__file__).read_bytes()))
    return report


if __name__=="__main__":
    try:
        result = audit()
        content = pack(result)
        if sys.argv[1:]==["--record"]:
            store(REPORT,content)
        elif sys.argv[1:]:
            raise ValueError("Invalid audit option")
        require(REPORT.read_bytes()==content,"Changed title audit")
        print(json.dumps(dict(cohort=result["cohort"],total=result["total"],
                              requests=result["requests"],SHA256=digest(content)),sort_keys=True))
        log = dict(ok=True, report_sha256=digest(content))
    except BaseException as exc:
        log = dict(ok=False,error=type(exc).__name__)
        raise
    finally:
        note(ROOT/"title_audit.jsonl",dict(at=now(),**log))
