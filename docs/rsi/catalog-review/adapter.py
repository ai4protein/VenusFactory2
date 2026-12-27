"""One-way delivery adapter. No raw reply, source text or test measurements in projections."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
import json
import sys
from access import ROOT as PUBLIC_HERE, sha, pack as wire, need

PUBLIC = PUBLIC_HERE.parent

PINS={"bibliography-review/metering.py":"30111f36b435c2de6cc168fcf11b826362c912a37010f4f144d765313c3a76b2",
      "bibliography-review/tally.py":"9e89ddee706a8592e58a82b177319c03ee0ef9803b2b3bdc212c8814f3695091",
      "version-links/delivery.py":"50d9d37c67514e23c78d0376783dcd087e8eba6283343ada511bcdb25c0a9d43"}
SERIOUS={"desktop_unavailable","model_unavailable","model_mismatch","effort_mismatch",
         "unexpected_tool","invalid_usage","transport_exception","invalid_cli_version"}
COUNTS=("input_tokens","output_tokens","total_tokens","cached_input_tokens","reasoning_output_tokens")



def runtime():
    for name,pin in PINS.items():
        need(sha((PUBLIC/name).read_bytes())==pin)
    sys.path.insert(0,str(PUBLIC/"bibliography-review"))
    import metering
    need(metering.delivery.MODEL=="gpt-6.3-astra" and metering.delivery.EFFORT=="ultra")
    need(set(COUNTS)==set(metering.delivery.COUNTERS))
    return metering


def now():
    return datetime.now(timezone.utc).isoformat()


def decode(record,fields,parser):
    if record["error"] is not None or record["problems"]:
        return None,"failed_delivery"
    try:
        reply=json.loads(record["raw"])
        need(type(reply) is dict and set(reply)==set(fields))
        need(all(type(v) is str and v.strip() for v in reply.values()))
        return parser(reply),"valid"
    except (ValueError,TypeError,KeyError,RecursionError):
        return None,"invalid_expression"


def deliver(meter,job,receipts):
    name,prompt,fields,parser=job
    path=receipts/(name+".json")
    row=meter.delivery.invoke(path,name,prompt,fields,timeout=720)
    meter.verify(row)
    need(row["id"]==name and row["prompt"]==prompt and row["prompt_sha256"]==sha(prompt.encode()))
    need(row["requested"]=="gpt-6.3-astra" and row["effort"]=="ultra" and row["timeout_limit"]==720)
    result,status=decode(row,fields,parser)
    if status=="valid":
        need(sha(row["raw"].encode())==row["answer_sha256"])
    issues=sorted(set(row["problems"])|({row["error"]} if row["error"] else set()))
    return dict(case=name,rule=result,status=status,issues=issues,
                requested=row["requested"],effort=row["effort"],version=row.get("version"),
                observed_model=row["actual_model"] is not None,
                observed_effort=row.get("observed_effort") is not None,seconds=row["seconds"],
                reconnections=row["reconnections"],usage={k:row[k] for k in COUNTS},
                cost_usd=row.get("cost_usd"),request=sha(prompt.encode()),
                receipt_digest=sha(path.read_bytes()))


def wave(meter,jobs,ledger):
    root=ledger.parent.resolve()
    receipts=root/"private"
    need(0<len(jobs)<=3 and not (root/"halted.json").exists())
    need(receipts.is_dir() and not receipts.is_symlink() and receipts.resolve().parent==root)
    need(len({j[0] for j in jobs})==len(jobs))
    import re
    for name,*_ in jobs:
        need(re.fullmatch(r"[a-z0-9-]{1,64}",name))
        need(not any((receipts/(name+ext)).exists() for ext in (".pending",".json")))
    # No worker launches a second call. A fatal event stops any subsequent wave.
    with ThreadPoolExecutor(max_workers=3) as pool:
        attempts=root/"attempts.jsonl"
        futures=[]
        for job in jobs:
            with attempts.open("ab") as f:
                f.write(wire(dict(event="reserved",name=job[0],prompt_digest=sha(job[1].encode()),utc=now())))
            futures.append(pool.submit(deliver,meter,job,receipts))
        events=[]
        failures=[]
        for future,job in zip(futures,jobs,strict=True):
            try:
                rec=future.result()
            except Exception as exc:
                failures.append(exc)
                with attempts.open("ab") as f:
                    f.write(wire(dict(event="failure",name=job[0],kind=type(exc).__name__,
                                      counters="unverified",utc=now())))
                continue
            with attempts.open("ab") as f:
                f.write(wire(dict(event=rec["status"],name=job[0],digest=sha(wire(rec)),utc=now())))
            with ledger.open("ab") as out:
                out.write(wire(rec))
            print(rec["case"],rec["status"],rec["usage"]["total_tokens"],
                  "reconnections",rec["reconnections"],flush=True)
            events.append(rec)
    if failures:
        raise failures[0]
    if any(SERIOUS.intersection(r["issues"]) for r in events):
        raise RuntimeError("terminal delivery")
    return events


def accounting(path):
    raw=path.read_bytes()
    rows=[json.loads(s) for s in raw.splitlines()]
    need(len(rows)==len({r["case"] for r in rows}))
    tokens={}
    for k in COUNTS:
        values=[r["usage"][k] for r in rows]
        need(all(v is None or type(v) is int and v>=0 for v in values))
        tokens[k]=sum(values) if None not in values else None
    print("requests",len(rows),"valid",sum(v["status"]=="valid" for v in rows),
          "total",tokens,"telemetry",sum(v["observed_model"] for v in rows),
          sum(v["observed_effort"] for v in rows),flush=True)
    return sha(raw)
