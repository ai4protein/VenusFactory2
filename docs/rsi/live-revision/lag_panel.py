"""Construct a chronological response panel only after blind eligibility and allocation."""
from collections import Counter
from datetime import date
import json
import sys

import lag_frame
import lag_calendar
import lag_rates
import lag_score
from reader import digest, require, save, wire

BASE, FOLDER = lag_frame.HERE, lag_frame.PRIVATE
CONFIG = BASE/"lag_allocation.json"
PANEL = BASE/"lag_panel.json"


def source():
    record = json.loads((BASE/"lag_population.json").read_bytes())
    path = FOLDER/"eligible.json"
    require(path.is_file() and not path.is_symlink() and not FOLDER.is_symlink(), "missing cohort")
    raw = path.read_bytes()
    require(digest(raw)==record["eligible"],"eligibility changed")
    rows = json.loads(raw)
    require(len(rows)==record["flow"]["eligible"]["records"],"mismatched eligibility")
    return record,rows


def allocate(rows,record):
    masked = [{k:r[k] for k in ("number","venue","date")} for r in rows]
    panels,info = lag_calendar.allocate(masked)
    require(len(panels)==info["panels"],"panel count")
    placed = [num for panel in panels for batch in panel for num in batch]
    require(len(set(placed))==len(placed),"reused paper")
    observed = {r["number"]:r for r in masked}
    venues = set()
    for panel in panels:
        group = {observed[n]["venue"] for batch in panel for n in batch}
        require(len(panel)==21 and not group & venues,"intersecting groups")
        venues.update(group)
        end = None
        for i,batch in enumerate(panel):
            dates = [date.fromisoformat(observed[n]["date"]) for n in batch]
            require(len(dates)>=(2 if i else 12) and
                    (not end or (min(dates)-end).days>7),"future availability")
            end = max(dates)
    if panels:
        require(len(placed)+info["waiting"]==len(rows),"unused observations")
    return panels,dict(population=digest(wire(record)),plan=digest(
        (BASE/"LAG_PROTOCOL.md").read_bytes().replace(b"\r\n",b"\n")),allocation=info)


def outcome(record):
    start = date.fromisoformat(record["date"])
    days = (date.fromisoformat(record["indexed"])-start).days
    return (record["venue"],start.weekday(),int(days>7)),days


def batch(state,rows):
    forecasts = tuple(state.predict(v,w) for v,w,_ in rows)
    return lag_score.aggregate(tuple((p,r[2]) for p,r in zip(forecasts,rows,strict=True)))


def replay(panel, observed):
    rates = lag_rates.Rates()
    periods, totals = [], []
    for i,keys in enumerate(panel):
        rows = tuple(observed[k][0] for k in keys)
        if i:
            periods.append(batch(rates,rows))
        rates.observe(rows)
        totals.append([len(rows),sum(r[2] for r in rows)])
    require(len(periods)==20,"length")
    return dict(observed=totals,windows=periods)


def intervals(records):
    counts = Counter()
    for _,days in records:
        counts["before" if days<0 else "same" if days==0 else "one_to_seven" if days<=7
               else "eight_to_ninety" if days<=90 else "later"] += 1
    return dict(counts)


def build(rows,panels,info):
    require(panels,"insufficient coverage")
    observed = {r["number"]:outcome(r) for r in rows}
    used = {n for p in panels for b in p for n in b}
    raw = [replay(p,observed) for p in panels]
    return dict(all_dates=intervals(observed.values()),
                included_dates=intervals(observed[n] for n in used),
                allocation=digest(wire(info)),panels=raw)


def main(mode):
    record,rows = source()
    panels,info = allocate(rows,record)
    if mode=="--allocate":
        save(CONFIG,info)
        print("count",len(panels),"capacity",info["allocation"]["attempts"],flush=True)
        return
    require(CONFIG.is_file() and CONFIG.read_bytes().replace(b"\r\n",b"\n")==wire(info),
            "register allocation first")
    out = build(rows,panels,info)
    save(PANEL,out)
    print("panels",len(panels),out["all_dates"],out["included_dates"],flush=True)


if __name__=="__main__":
    require(sys.argv[1:] in (["--allocate"],["--score"]),"arguments")
    main(sys.argv[1])
