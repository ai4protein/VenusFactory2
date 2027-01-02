"""Read only public projections. Reconcile reservations, program hashes and reported usage."""
from datetime import datetime
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from study_runtime import editions as e
from editions import need,sha,document,pack
import alert_protocol as plan
import routing as schedule
from access_charges import OPEN, END, audit


def reconcile(g, manifest, record, proof, settings, arguments, *, after=None):
    sequence = schedule.groups(g)
    names = [case for block in sequence for case in block]
    n = len(names)
    need(g == manifest["generation"] == record["generation"] == proof["generation"])
    need(set(proof) == {"plan","generation","records","arguments","ledger"})
    need(set(record) == {"generation","responses","charges","events"})
    need(proof["plan"] == sha(pack(manifest)) and proof["records"] == sha(pack(record)))
    need(proof["arguments"] == arguments)
    need(settings["requested"] == "gpt-6.3-astra" and settings["effort"] == "ultra")
    need(set(manifest["details"]) == set(names))
    need([[k for k,h in row] for row in manifest["order"]] == sequence)
    rows,events,counts = (record[k] for k in ("responses","events","charges"))
    need([r["case"] for r in rows] == names and len({r["receipt"] for r in rows}) == n)
    need(len(events) == 2*len(sequence) and proof["ledger"] == sha(b"".join(map(pack,events))))
    for j,batch in enumerate(sequence):
        begin,end = events[2*j:2*j+2]
        need(set(begin) == OPEN and set(end) == END)
        need(begin["event"] == "reserved" and end["event"] == "terminal")
        need(begin["index"] == end["index"] == j)
        need(begin["plan"] == end["plan"] == proof["plan"])
        need(begin["executable"] == end["executable"] == settings["executable"])
        need(end["started"] == sorted(batch))
        group = rows[3*j:3*j+3]
        need(begin["cases"] == manifest["order"][j] == [[r["case"],r["request"]] for r in group])
        need(end["responses"] == [sha(pack(s)) for s in group])
        for event in (begin,end):
            t = datetime.fromisoformat(event["utc"])
            need(t.utcoffset().total_seconds() == 0 and (after is None or after <= t))
            after = t
    for r in rows:
        audit.assignment(r,settings)
        need(r["pending"] is r["interruption"] is None and audit.valid(r["receipt"]))
        need(r["status"] in ("valid","invalid_expression") and r["issues"] == [])
        need(r["version"] == settings["cli"] and r["exit_code"] == 0)
        need((r["rule"] is None) == (r["status"] == "invalid_expression"))
        if r["rule"] is not None:
            schedule.verify.canonical(r["rule"])
        need(r["usage"]["total_tokens"] is not None and r["source"] in ("reported","summed"))
        need(type(r["reconnects"]) is int and r["reconnects"] >= 0)
    lengths = [r["input_bytes"] for r in rows]
    need(manifest["shortest"] == min(lengths) and manifest["longest"] == max(lengths))
    need(manifest["different"] == len({r["request"] for r in rows}))
    need(g > 1 or manifest["different"] == 1)
    need(set(counts) == {"all","arm"} and set(counts["arm"]) == set(schedule.arms(g)))
    audit.totals(rows,counts["all"])
    for arm in schedule.arms(g):
        subset = [r for r in rows if r["case"].split("-")[2] == arm]
        need(len(subset) == schedule.BLOCKS)
        audit.totals(subset,counts["arm"][arm])
    return dict(generation=g,assignments=n,closure=sha(pack(proof)),records=proof["records"],
                signature=manifest["signature"],programs=sha(pack([[r["case"],r["rule"]] for r in rows])),
                tokens=counts["all"]["measured"]["total_tokens"],
                status=counts["all"]["response_status"],end=events[-1]["utc"])


def runtime(protocol):
    return document(plan.previous.prior.prior.PREV/"runtime.json",protocol["inputs"]["runtime"])


def earlier(g,signature,previous,protocol):
    need(e.integer(g,1,6))
    closed = []
    for j in range(g-1,0,-1):
        prompts,charges,delivery,verified = plan.files(j)
        verdict = document(verified,schedule.digest(previous))
        receipt = document(delivery,verdict["closure"])
        manifest = document(prompts,receipt["plan"])
        need(manifest["signature"] == signature and manifest["generation"] == j)
        closed.append((j,manifest,document(charges,receipt["records"]),receipt,verdict))
        previous = manifest["previous"]
    need(previous is None)
    settings = runtime(protocol)
    rows,after = [],None
    for j,manifest,data,receipt,verdict in reversed(closed):
        result = reconcile(j,manifest,data,receipt,settings,protocol["inputs"]["restricted"],after=after)
        need(verdict == result)
        rows.extend(data["responses"])
        after = datetime.fromisoformat(verdict["end"])
    need(len({r["receipt"] for r in rows}) == len(rows))
    return rows,after


def run(args):
    need(len(args) == 3 and args[0] in ("--record","--check") and args[1] in tuple("12345"))
    sys.addaudithook(e.offline)
    g = int(args[1])
    prompts,charges,delivery,verified = plan.files(g)
    receipt = document(delivery,schedule.digest(args[2]))
    manifest = document(prompts,receipt["plan"])
    sig = manifest["signature"]
    protocol = plan.locked(sig)
    past,after = earlier(g,sig,manifest["previous"],protocol)
    data = document(charges,receipt["records"])
    result = reconcile(g,manifest,data,receipt,runtime(protocol),protocol["inputs"]["restricted"],after=after)
    seen = past+data["responses"]
    need(len({v["receipt"] for v in seen}) == len(seen))
    print("generation",g,"status",result["status"],"tokens",result["tokens"])
    print("verified",plan.save(verified,result,args[0]=="--record"))


if __name__ == "__main__":
    run(sys.argv[1:])
