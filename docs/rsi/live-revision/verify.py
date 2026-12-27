"""Reproduce the numerical evidence without model credentials, network or private data."""
from collections import Counter
import json
import os
import subprocess
import sys

import loop
import pilot
import audit_loop
import audit_slots
import audit_hull
import audit_effects
import audit_supply
import diagnostics
import writer_check
import bounds
import lag_transfer
import lag_estimates
import interactions
import nomination
import nominator
import native_check
from reader import require, wire, digest

ROOT = loop.BASE.parents[2]


def read(name):
    f = loop.BASE/(name+".json")
    require(f.is_file() and not f.is_symlink(),"absent or indirect "+name)
    data = loop.read(f)
    obj = json.loads(data)
    require(wire(obj)==data,"changed JSON "+name)
    return obj


def same(name,obj):
    require(wire(read(name))==wire(obj),"changed result "+name)
    print("recomputed",name,flush=True)


def population():
    info = read("lag_allocation")
    population = read("lag_population")
    receipts = read("lag_collection")
    frame = read("lag_frame")
    events = read("lag_log")
    require(receipts["log"]==digest(wire(events)) and receipts["frame"]==digest(wire(frame))
            and receipts["requests"]==dict(Counter(e["stage"] for e in events))
            and receipts["count"]==frame["counts"]["2022"],"frame")
    prefix = read("day_stop")
    require(events[:len(prefix["events"])]==prefix["events"],"lost initial stop")
    require(info["plan"]==digest(loop.read(loop.BASE/"LAG_PROTOCOL.md")) and
            info["population"]==digest(wire(population)) and
            population["collection"]==digest(wire(receipts)) and
            population["prior"]==digest(wire(read("prior_domains"))),"sample lineage")
    require(sum(population["flow"]["flow"].values())==receipts["count"] and
            population["flow"]["flow"]["eligible"]==info["allocation"]["eligible"],
            "eligibility")
    bank = read("lag_panel")
    cfg = info["allocation"]
    require(bank["allocation"]==digest(wire(info)) and cfg["panels"]==len(bank["panels"])==
            next(t["k"] for t in cfg["attempts"] if t["feasible"]),"capacity")
    require(sum(bank["all_dates"].values())==cfg["eligible"]==cfg["waiting"]+
            sum(bank["included_dates"].values()),"publication counts")
    for item,sizes in zip(bank["panels"],cfg["batch_sizes"],strict=True):
        require(len(sizes)==21 and [n for n,k in item["observed"]]==sizes and
                sizes[1:]==[r["n"] for r in item["windows"]],"calendar coverage")
    return bank


def verify():
    bank = population()
    material = read("bounds")
    same("bounds",bounds.run(bank))
    print(audit_hull.verify(bank,material))
    source = read("supply")
    audit_supply.verify_public(bank,source)
    report = read("pilot")
    require(not report["stopped"],"incomplete requests")
    pilot.main("--replay")
    print(audit_slots.verify(report,read("pilot_lock")))
    require(audit_loop.verify(report),"historical decisions")
    same("writer_check",dict(source=digest(wire(report)),contrasts=writer_check.inspect(report)))
    same("diagnostics",diagnostics.summarize(report))
    transfer = read("lag_transfer")
    same("lag_transfer",lag_transfer.rollout(bank,report))
    est = read("lag_estimates")
    same("lag_estimates",lag_estimates.summarize(transfer))
    require(audit_effects.verify(transfer,est,bank,report),"independent scores")
    same("interactions",interactions.run(bank,report,transfer))
    same("nomination",nomination.study(source,report))
    same("nominator",nominator.run(source))
    same("native",native_check.compare(report,bank,transfer))
    import successor_exchange as exchange
    import donors
    crossed = exchange.study(report)
    same("exchange",crossed)
    same("donors",donors.report(crossed,report))
    print("Verified public numerical history and calendar scores. Private cohorts and service identities are separate.")


def suite():
    env = os.environ.copy()
    env.update(PYTHONPATH=os.pathsep.join(map(str,[ROOT,ROOT/"src"])),PYTHONDONTWRITEBYTECODE="1")
    for cwd,args in [(loop.BASE,()),(ROOT,("-s","tests/rsi","-p","test_offline_replay.py"))]:
        subprocess.run([sys.executable,"-B","-S","-m","unittest","discover",*args],
                       cwd=cwd,env=env,check=True)


if __name__=="__main__":
    require(len(sys.argv)==1,"no arguments")
    verify()
    suite()
