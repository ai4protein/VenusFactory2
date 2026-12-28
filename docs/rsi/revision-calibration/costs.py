"""Reconcile spend by arm, wave and delivery status. Missing is not zero."""
from collections import Counter
from datetime import datetime
import json
from rounds import HERE, ARMS, need, pack, save
import sys

FIELDS = ("input_tokens","output_tokens","total_tokens","cached_input_tokens","reasoning_output_tokens")


def summary(rows):
    def total(field):
        xs = [r["usage"][field] for r in rows]
        need(all(x is None or type(x) is int and x>=0 for x in xs))
        return None if None in xs else sum(xs)
    return dict(calls=len(rows),states=dict(Counter(r["status"] for r in rows)),
                known=sum(r["usage"]["total_tokens"] or 0 for r in rows),
                missing=sum(r["usage"]["total_tokens"] is None for r in rows),
                totals={k:total(k) for k in FIELDS},reconnects=sum(r["reconnections"] for r in rows),
                reported_model=sum(r["observed_model"] for r in rows),
                reported_effort=sum(r["observed_effort"] for r in rows),
                prices=sum(r["cost_usd"] is not None for r in rows),
                seconds=round(sum(r["seconds"] for r in rows),4))


def accounting(rows):
    keys = [f"revision-{i}-{a}-{g}" for a in ARMS for i in range(3) for g in range(1,5)]
    need(sorted(r["case"] for r in rows)==sorted(keys))
    for row in rows:
        usage = row["usage"]
        need(row["requested"]=="gpt-6.3-astra" and row["effort"]=="ultra")
        need(set(usage)==set(FIELDS))
        a,b,c,d,e = [usage[k] for k in FIELDS]
        need(None in (a,b,c) or a+b==c)
        need((None in (a,d) or d<=a) and (None in (b,e) or e<=b))
    return dict(all=summary(rows),unsuccessful=summary([r for r in rows if r["status"]!="valid"]),
                arms={a:summary([r for r in rows if r["case"].split("-")[2]==a]) for a in ARMS},
                waves={str(g):summary([r for r in rows if r["case"].endswith("-"+str(g))])
                       for g in range(1,5)})


def read(name):
    return list(map(json.loads,(HERE/(name+".jsonl")).read_bytes().splitlines()))


def report():
    lock = json.loads((HERE/"frozen.lock").read_bytes())
    opening = next(r for r in read("calibration") if r.get("stage")=="open")
    need(datetime.fromisoformat(lock["utc"]) < datetime.fromisoformat(opening["time"]))
    events = read("acquisition")
    batches = [r for r in events if r.get("stage")=="metadata"]
    ok = [r for r in batches if r["state"]=="ok"]
    need([r["batch"] for r in ok]==list(range(102)))
    need(sum(r["returned"] for r in ok)==sum(r["requested"] for r in ok)==30510)
    return dict(models=accounting(read("requests")),
                titles=dict(attempts=len(batches),success=len(ok),failed=len(batches)-len(ok),
                            status=dict(Counter(str(r.get("http")) for r in batches))),
                episodes=dict(development=376,calibration=534),
                paid_per_path={part:dict(support=n*16,selected=n*2,audit_extra=n*6,
                                         unique=n*24) for part,n in
                               (("development",376),("calibration",534))})


def main(create):
    path = HERE/"costs.json"
    obj = report()
    if create:
        save(path,obj)
    need(path.read_bytes()==pack(obj))
    print(obj["models"]["all"],obj["titles"])


if __name__=="__main__":
    need(sys.argv[1:] in ([],["--create"]))
    main(bool(sys.argv[1:]))
