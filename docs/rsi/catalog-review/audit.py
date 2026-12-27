"""Cross-check raw score units, paths, release digests and metering projections."""
from collections import Counter
import re

from access import need, pack, sha
from procedure import ARMS, panel
from metrics import predictions, milli

COUNTERS = ("input_tokens","output_tokens","total_tokens","cached_input_tokens","reasoning_output_tokens")


def metering(records, attempts):
    need(len(records)==len({v["case"] for v in records}))
    need(3<=len(records)<=30)
    names = {r["case"] for r in records}
    need({r["name"] for r in attempts}==names)
    statuses = Counter()
    for v in records:
        name = v["case"]
        need(re.fullmatch(r"writer-[012]-(g0|g[123]-(aligned|reassigned|unaided))",name))
        history = [x for x in attempts if x["name"]==name]
        need(len(history)==2 and history[0]["event"]=="reserved")
        need(history[0]["prompt_digest"]==v["request"] and history[1]["digest"]==sha(pack(v)))
        need(history[1]["event"]==v["status"] and history[0]["utc"]<=history[1]["utc"])
        need(v["requested"]=="gpt-6.3-astra" and v["effort"]=="ultra")
        need(all(re.fullmatch("[a-f0-9]{64}",v[k]) for k in ("request","receipt_digest")))
        need(type(v["reconnections"]) is int and v["reconnections"]>=0)
        need(all(type(v[k]) is bool for k in ("observed_model","observed_effort")))
        usage = v["usage"]
        need(set(usage)==set(COUNTERS))
        need(all(x is None or type(x) is int and x>=0 for x in usage.values()))
        i,o,t,cache,reason = [usage[k] for k in COUNTERS]
        if None not in (i,o,t):
            need(i+o==t)
        if cache is not None and i is not None:
            need(cache<=i)
        if reason is not None and o is not None:
            need(reason<=o)
        statuses[v["status"]] += 1
    def total(rows):
        result = {}
        for k in COUNTERS:
            counts = [v["usage"][k] for v in rows]
            result[k] = None if None in counts else sum(counts)
        return result
    groups = {a:[v for v in records if v["case"].endswith("-"+a)] for a in ("g0",*ARMS)}
    return dict(requests=len(records), totals=total(records), status=dict(statuses),
                by_group={k:dict(slots=len(v), usage=total(v)) for k,v in groups.items()},
                confirmed_model=sum(v["observed_model"] for v in records),
                confirmed_effort=sum(v["observed_effort"] for v in records),
                reconnections=sum(v["reconnections"] for v in records))


def verify_votes(series, initial, data, results):
    """Recompute every warm and cold loss directly from the two original forecasts."""
    counts = data["rows"]
    scores = predictions(series,initial,panel(data))
    for arm in ARMS:
        for g in range(4):
            for method, report in results["profiles"][arm][g].items():
                loss, forced, enter, keep = 0, 0, 0, 0
                for line in range(3):
                    for h in range(3):
                        choices = scores[arm,g,method,line,h]
                        for (k,_,t,z), (gain,extra,a,b) in zip(counts,choices,strict=True):
                            def penalty(v,m):
                                return m*(20-v)**2+(3-m)*v**2
                            local = 4*(k+1)
                            first = penalty(local if a else 5,t)
                            second = penalty(local if a*b else 5,z)
                            audit = penalty(local if b else 5,z)
                            need(gain==penalty(5,t)+penalty(5,z)-first-second)
                            need(extra==2*(penalty(5,z)-audit))
                            loss += first + second
                            forced += 2*audit
                            enter += a
                            keep += b
                need(abs(report["loss"]-milli(loss,9*len(counts)))<=2e-8)
                need(abs(report["forced_loss"]-milli(forced,9*len(counts)))<=2e-8)
                need((report["enter"],report["forced_keep"])==(enter,keep))
    need(all(results["profiles"][a][0]==results["profiles"]["aligned"][0] for a in ARMS))
    return True
