"""Numerical replay from anonymous counts and previously frozen decision programs."""
import json

import accounting
import assess
from check_effects import check_effects
from check_feedback import check_feedback
import feedback
from forecast import sources, SIGNATURE, verified
from matching import HERE, ARCHIVE
from access import need, pack, sha
from seasons import pin


def budget():
    ledger = json.loads(verified(ARCHIVE/"programs.lock",SIGNATURE))
    data = verified(ARCHIVE/"requests.jsonl",ledger["requests"])
    entries = list(map(json.loads,data.splitlines()))
    need(len(entries)==30 and all(r["status"]=="valid" and
         r["requested"]=="gpt-6.3-astra" and r["effort"]=="ultra" for r in entries))
    need(all(r["usage"]["total_tokens"]==r["usage"]["input_tokens"]+r["usage"]["output_tokens"]
             for r in entries))
    amounts = {k:sum(r["usage"][k] for r in entries)
               for k in ("input_tokens","output_tokens","total_tokens")}
    need(amounts["total_tokens"]==867573)
    need(sum(r["reconnections"] for r in entries)==120)
    return amounts


def run(folder, split, primary, secondary):
    print("Earlier proposal campaign only", budget(), flush=True)
    accounting.stop((folder/"stopped.json").read_bytes())
    summary = json.loads((folder/"collection.json").read_bytes())
    flow = json.loads((folder/"flow.json").read_bytes())
    need(summary["checkpoints"][-1]["seal"]==split)
    print("Archive population",accounting.check(flow,summary),flush=True)
    need(flow["pin"]==pin())
    # Both locks must match a fresh reconstruction before scoring either study.
    first = verified(folder/"decisions.lock",primary)
    second = verified(folder/"feedback.lock",secondary)
    need(assess.prepare(folder,split)==first and feedback.lock(folder,split)==second)
    raw = assess.evaluate(folder,split,primary)
    extra = feedback.score(folder,split,secondary)
    need((folder/"results.json").read_bytes()==raw and (folder/"feedback.json").read_bytes()==extra)
    held = json.loads((folder/"test.json").read_bytes())
    tracks = sources()
    need(check_effects(held,json.loads(first)["learning"],tracks,json.loads(raw)["results"]))
    need(check_feedback(held,json.loads(second)["learning"],tracks,json.loads(extra)["results"]))
    report = json.loads(extra)
    need(report["all_gates"] == (len(held)==2 and
         all(v["aligned"]["passed"] for v in report["results"].values())))
    print("Independent paired effects and delayed corrections agree",flush=True)
    return sha(pack(dict(inputs=split,primary=primary,secondary=secondary,programs=SIGNATURE,
                         results=sha(raw),feedback=sha(extra),accounting=sha(pack(summary)))))


if __name__=="__main__":
    manifest = json.loads((HERE/"replay.lock").read_bytes())
    print(run(HERE,**manifest))
