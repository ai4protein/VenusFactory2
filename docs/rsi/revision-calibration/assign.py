"""Verify a pinned article inventory before accessing a single decision."""

from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

HOME = Path(__file__).resolve().parent
BASE = HOME.parent/"screening-frame"
sys.path.insert(0, str(BASE))
from supplement import XL, SORT, digest, log, need, pack, retrieve, save
from roster import PIN
from collect import partition, previous
from check_assignment import verify_assignment
from recheck import check_chunks, historic
from capacity import capacity

FLOW = "4b35f497d3a41348430bc00d15bb93f66a25f945d21a216f3a97658db0961011"
LEDGER = "20c97df4ad4c92436c9b029b83fef6c961bbac551f90bcc3004f59c5d34df3c4"
ROSTER = "2d5d2225e0cb46ce2e96cacfe31b3736db99df41644d657fef8389a414daf7d7"
ALLOWED = ("fit", "development", "calibration")


def ordered(prefix, keys):
    return sorted(keys, key=lambda i: digest((prefix+i).encode("ascii")))


def episodes(rows):
    """Return lists of triples of pools, one list for each usable journal."""
    journals = defaultdict(lambda:defaultdict(list))
    for i, (year, venue, _, _) in rows.items():
        journals[venue][year].append(i)
    result = []
    for key in ordered("vf-journal-02/", journals):
        years = journals[key]
        series = sorted((y,len(items)) for y, items in years.items())
        k = capacity(series)//24
        if not k:
            continue
        blocks, issued = [], []
        for year, _ in series:
            issued.extend(years[year])
            if len(issued) >= k*8:
                block = ordered("vf-pool-02/"+str(len(blocks))+"/", issued)[:8*k]
                blocks.append([block[i:i+8] for i in range(0,len(block),8)])
                issued = []
                if len(blocks) == 3:
                    break
        need(len(blocks) == 3)
        tasks = list(zip(*blocks, strict=True))
        for a,b,c in tasks:
            y = lambda pool: [rows[i][0] for i in pool]
            need(max(y(a)) < min(y(b)) and max(y(b)) < min(y(c)))
        result.append(tasks)
    return result


def flatten(data):
    return [i for journal in data for episode in journal for block in episode for i in block]


def cohort(rows, prior, pins):
    count = lambda col: Counter(r[col] for r in rows.values() if r[col])
    titles, dois = count(2), count(3)
    parts = {p:{} for p in (*ALLOWED, "evaluation")}
    for i, row in rows.items():
        y, venue, title, doi = row
        if (y and venue and title and title not in prior and titles[title] == 1
                and (not doi or dois[doi] == 1)):
            parts[partition(venue)][i] = row
    need({p:digest(pack([[i,*part[i]] for i in sorted(part)]))
          for p,part in parts.items()} == pins)
    pools = {p:episodes(parts[p]) for p in ALLOWED[1:]}
    selected = {"fit":ordered("vf-training-02/",parts["fit"])}
    selected.update({p:flatten(tasks) for p,tasks in pools.items()})
    guard(selected, rows)
    return pools, selected


def guard(selected, rows):
    need(set(selected) == set(ALLOWED))
    seen = set()
    for part in ALLOWED:
        keys = selected[part]
        need(keys and len(set(keys)) == len(keys) and seen.isdisjoint(keys))
        need(all(partition(rows[i][1]) == part for i in keys))
        seen.update(keys)


def checked(path, pin):
    data = path.read_bytes()
    need(digest(data) == pin)
    return data


def restore(wheel, cache, events):
    checked(wheel, XL)
    sys.path.insert(0, str(wheel.resolve()))
    import cells
    raw = retrieve(events, PIN)
    index = cells.numbers(raw)
    numbers = sorted(index, key=lambda v:digest(SORT+v.encode("ascii")))
    need(digest(pack(numbers)) == ROSTER)
    audit = lambda row: log(events,row)
    ids, titles = historic(lambda k,u,h: previous.get(k,u,h,audit))
    refused = set().union(*ids.values())
    prior = set().union(*titles.values())
    batch = [i for i in numbers if i not in refused]
    flow = json.loads(checked(BASE/"flow.json",FLOW))
    groups = json.loads(checked(BASE/"groups.json",flow["groups_pin"]))
    need(len(refused) == flow["prior_ids"] and len(prior) == flow["prior_titles"])
    ledger = list(map(json.loads, checked(BASE/"retrieval.jsonl",LEDGER).splitlines()))
    counts = [r for r in ledger if r.get("stage") == "metadata" and r["state"] == "ok"]
    pins = [r for r in ledger if r.get("stage") == "progress"]
    need([r["batch"] for r in counts] == [r["batch"] for r in pins] == list(range(218)))
    rows = check_chunks(cache,batch,{j:(c["requested"],p["response"])
                                     for j,(c,p) in enumerate(zip(counts,pins,strict=True))})
    verify_assignment(batch,prior,rows,flow,groups)
    pools, selected = cohort(rows,prior,flow["fingerprints"])
    need([len(pools[p]) for p in ALLOWED[1:]] == [63,61] and len(selected["fit"]) == 8670)
    audit(dict(stage="allocation",state="ok",samples={p:len(v) for p,v in selected.items()},
               episodes={p:sum(map(len,v)) for p,v in pools.items()},
               selection=digest(pack(selected)),pools=digest(pack(pools))))
    return raw,index,rows,pools,selected


def read_part(raw,index,rows,selected,part):
    import cells
    need(part in ALLOWED)
    guard(selected,rows)
    indices = {index[i] for i in selected[part]}
    need(len(indices)==len(selected[part]))
    header, values = cells.project(raw, indices)
    need(set(values) == indices)
    return header, {i:values[index[i]] for i in selected[part]}
