"""Bounded dispatch and sealed numerical replay. See PROTOCOL.md."""
import json
from pathlib import Path
import sys
import traceback

from library import HERE, CATALOG
import sample
import pilot
from access import need, pack, sha
import campaign as run
import correction
import diagnosis
import independent
import readout


def methods():
    return sha(pack(run.code()))


def inputs(data, seal):
    control = run.sealed(data/"split.lock", seal)
    flow = run.sealed(data/"flow.json", control["flow"])
    initial = run.sealed(data/"pilot.json", flow["pilot"])
    need(control["protocol"]==flow["protocol"]==sample.pin())
    need(initial["lock"]==pilot.pin() and initial["results"]["advance"])
    need(initial["results"]==pilot.support(initial["rows"],initial["groups"]))
    need(flow["capacity"]["advance"] and flow["sample_gate"])
    need([x["year"] for x in flow["panels"]]==list(sample.YEARS))
    need(all(x["usable"] and x["support"]==12 and x["score"]==x["components"]
             and x["largest"]==1 for x in flow["panels"]))
    need([x["score"] for x in flow["panels"][:-1]]==[24]*6)
    need(80<=flow["panels"][-1]["score"]<=120)
    return control


def dispatch(data, destination, seal, expected):
    need(expected==methods())
    inputs(Path(data),seal)
    run.main(data,destination,seal,expected)


def assess(data, dest, signature, *, publish=False):
    """Reconstruct the deliveries and adjudications before any test evaluation."""
    item = run.sealed(dest/"programs.lock",signature)
    need(item["methods"]==methods())
    seal = item["split"]
    split = inputs(data,seal)
    primary = readout.replay(data,dest,signature)
    if publish:
        run.write(dest/"results.json",primary)
        print("Primary",sha(pack(primary)),primary["resources"],flush=True)
    else:
        need(pack(primary)==(dest/"results.json").read_bytes())
    test = run.sealed(data/"held.json",split["held"])
    policies = run.sealed(dest/"policies.json",item["policies"])
    requests = readout.lines(dest/"requests.jsonl",item["requests"])
    init = [r["rule"] or dict(entry=0,keep=0) for r in requests[:3]]
    report = primary["results"]
    need(independent.check(test,policies,init,report))
    delivered = all(r["status"]=="valid" for r in requests[:3])
    signs = all(report["intervals"][k]["interval"][0]>0 for k in ("frozen","reassigned","unaided"))
    need(report["transfer"]==(delivered and signs))
    print("Independent decisions and intervals agree",flush=True)
    detail = diagnosis.analyse(test,policies,requests,report)
    release = run.source(data,seal)
    blocks = [release(j) for j in range(6)]+[test]
    shadow = correction.analyse(blocks.__getitem__,policies,requests)
    for name,value in (("attribution.json",detail),("corrections.json",shadow)):
        if publish:
            run.write(dest/name,value)
        else:
            need(pack(value)==(dest/name).read_bytes())
    print("Transfer, adaptation, positive increments",report["transfer"],
          report["learning"],report["increments_positive"])
    print(sha(pack([primary,detail,shadow])))


def main(args):
    if args==["pins"]:
        print(pilot.pin(),sample.pin(),methods())
    elif len(args)==5 and args[0]=="dispatch":
        dispatch(*args[1:])
    elif len(args)==4 and args[0]=="score":
        data,out = map(Path,args[1:3])
        need(not (out/"results.json").exists())
        assess(data,out,args[3],publish=True)
    elif not args:
        final = json.loads((HERE/"results.json").read_bytes())
        assess(HERE,HERE,final["programs"])
    else:
        raise ValueError("Expected pins, dispatch or score")


if __name__=="__main__":
    try:
        main(sys.argv[1:])
    except BaseException as exc:
        print(type(exc).__name__,[v.lineno for v in traceback.extract_tb(exc.__traceback__)],flush=True)
        raise SystemExit(1) from None
