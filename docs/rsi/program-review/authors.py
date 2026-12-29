"""Precommitted four-wave authorship. Only the dispatch entry point may request a model."""
from collections import Counter
import json
from pathlib import Path
import sys
import traceback

from feasibility import compute, display
from menu import ARMS, AUDIT, HERE, ROOT, Selector, digest, need, pack, read_cases, save
import provenance

sys.path.insert(0,str(HERE.parent/"catalog-review"))
import adapter
sys.path.pop(0)

FIELDS=("install","restore","prediction")
PREDICTIONS=("loss","missed","adoption","reversal")
OUTPUTS=("requests.jsonl","attempts.jsonl","feedback.jsonl","judges.json")
MODEL="gpt-6.3-astra"
EFFORT="ultra"
RESERVED=HERE.parents[3]/"program-review-writers"
MESSAGE="""Write a general rule to approve, decline or roll back a whole program for predicting database links on anonymous literature. No tools. A journal case has three versions, ordered 0 keep the incumbent, 1 install an offer, 2 restore a displaced predecessor. Your rule will see an observed audit of the three programs on four papers and their forecasts on another four, never outcomes of the latter. It makes ONE decision per case. Minimize expected total Brier loss on unseen outcomes, not just a component. Each paper averages two binary flags under six contexts. Journals have equal weight. A change may help one component while increasing total loss.

Return install and restore as strings, each a bare field name or a JSON expression encoded as a string. Each is an absolute score versus keep=0. Highest wins, ties keep then install. Features are signed real values in [-1,1], NOT scaled. a,r: audit mean Brier benefit of install,restore versus keep; s,t: paired standard errors on four papers; w,v: fractions of four papers with positive benefit; d,e: RMS forecast displacements from incumbent on unscored papers; x,y: mean signed forecast shifts on these papers. Only these ten variables; positive benefit means lower loss. Syntax: number up to 6 decimals with absolute value at most 8, variable, or JSON array with operator then arguments. Unary abs; binary add sub mul div min max; ternary ifpos(condition,then,else) for strictly positive condition. Binary operations clip to [-32,32]; division returns zero when absolute denominator below 0.000001. Scores clip to [-1,1], six decimals. Depth at most 8 and at most 48 nodes, 2400 characters for EACH expression. A legal example is ["sub","a","s"]. You may keep the current rule or change either or both expressions. Name one metric expected to decrease versus current on new data in prediction: loss, missed, adoption, reversal.

The report, if available, describes a new completed wave using actual or reassigned terminal feedback. Numeric losses, costs and gains in THE REPORT ONLY are multiplied by 10000. 'active' describes your rule, 'audit' uses install=a restore=r. Both give mean Brier loss and regret, choices, harmful counts, harm cost averaged over all decisions, contribution to improvement over keeping, strict wins taken and available. Harm by action: missed benefit when keeping; positive loss increase over keeping for adoption or reversal. Bins key digits: chosen action, audit winner, then 1 if any challenger has audit gain greater than its standard error, else 0. Values [case count,harm count,mean harm cost,mean install benefit,mean restore benefit,unique best counts for keep,install,restore]. Menus in a journal share outcomes. No identities or text are available.
"""


def parse(fields):
    prediction=fields["prediction"].strip()
    need(prediction in PREDICTIONS)
    return dict(program=Selector.decode(fields).export(),prediction=prediction)


def prompt(active,report):
    return MESSAGE+pack(dict(current=active.export(),report=report)).decode()


def signature():
    sources=[p for p in HERE.iterdir() if p.suffix==".py" or p.name in (
        "design.md","sampling.md","conventions.md","resume.md","flow.json","development.json",
        "offers.json","qualification.json","ranges.jsonl","count.jsonl","bundle.txt")]
    for line in (HERE/"bundle.txt").read_text("ascii").splitlines()[1:]:
        p=ROOT/line
        need(p.is_file() and p.resolve().is_relative_to(ROOT))
        sources.append(p)
    return digest(pack({p.relative_to(ROOT).as_posix():digest(p.read_bytes()) for p in sources}))


def qualified():
    status=compute()
    need(status["advance"] and pack(status)==(HERE/"qualification.json").read_bytes())
    return read_cases()


def run(waves,send,record):
    need(len(waves)==4)
    keys=list((j,a) for j in range(3) for a in ARMS)
    rules=dict.fromkeys(keys,AUDIT)
    result={k:dict(line=k[0],arm=k[1],active=[AUDIT.export()],events=[]) for k in keys}
    for generation,wave in enumerate(waves,1):
        jobs={}
        for key in keys:
            line,arm=key
            report=display(rules[key],wave,arm)
            text=prompt(rules[key],report)
            case=f"judge-{line}-{arm}-{generation}"
            record(dict(case=case,request=digest(text.encode()),display=digest(pack(report))))
            jobs[key]=case,text,FIELDS,parse
        for turn in range(3):
            batch=[(i,ARMS[(i+generation-1+turn)%3]) for i in range(3)]
            responses=send([jobs[key] for key in batch])
            need(len(responses)==3)
            for key,row in zip(batch,responses,strict=True):
                name,text=jobs[key][:2]
                need(name==row["case"] and digest(text.encode())==row["request"])
                need(row["requested"]==MODEL and row["effort"]==EFFORT)
                rule=row["rule"]
                need(row["status"] in ("valid","invalid_expression","failed_delivery"))
                need((row["status"]=="valid")== (rule is not None))
                if rule is not None:
                    need(rule["prediction"] in PREDICTIONS)
                    rules[key]=Selector(rule["program"])
                result[key]["active"].append(rules[key].export())
                result[key]["events"].append(dict(status=row["status"],rule=rule))
    return dict(lines=list(result.values()))


def costs(rows):
    def total(group):
        fields={}
        for name in adapter.COUNTS:
            obs=[row["usage"][name] for row in group]
            need(all(x is None or type(x) is int and x>=0 for x in obs))
            fields[name]=None if None in obs else sum(obs)
        for row in group:
            provenance.check(row["usage"],row["total_source"])
        return dict(n=len(group),valid=sum(row["status"]=="valid" for row in group),
                    sources=Counter(row["total_source"] for row in group),usage=fields,
                    reconnects=sum(row["reconnections"] for row in group),
                    echoed=[sum(row[k] for row in group) for k in ("observed_model","observed_effort")])
    need(len(rows)==len({v["case"] for v in rows})==36)
    result={arm:total([r for r in rows if "-"+arm+"-" in r["case"]]) for arm in ARMS}
    need(all(r["n"]==12 for r in result.values()))
    return dict(all=total(rows),arms=result)


def complete(usage):
    return usage["all"]["valid"]==36 and all(usage["all"]["usage"][k] is not None
                  for k in ("input_tokens","output_tokens","total_tokens"))


def verify():
    lock=json.loads((HERE/"judges.lock").read_bytes())
    need(signature()==lock["method"])
    files={k:(HERE/k).read_bytes() for k in OUTPUTS}
    need({k:digest(v) for k,v in files.items()}==lock["outputs"])
    receipts,attempts,feedback=[list(map(json.loads,files[k].splitlines())) for k in OUTPUTS[:3]]
    need(len(receipts)==len(feedback)==36 and len(attempts)==72)
    for i,row in enumerate(receipts):
        index=i//3*6+i%3
        first,last=attempts[index],attempts[index+3]
        need(first["name"]==row["case"]==last["name"])
        need(first["event"]=="reserved" and last["event"]==row["status"])
        need(first["prompt_digest"]==row["request"] and last["digest"]==digest(adapter.wire(row)))
    seen,expected=iter(receipts),iter(feedback)
    def record(event):
        need(event==next(expected,None))
    result=run(qualified(),lambda requests:[next(seen) for job in requests],record)
    need(next(seen,None) is next(expected,None) is None)
    need(pack(result)==files["judges.json"])
    return result,costs(receipts)


def dispatch(method):
    out=RESERVED
    need(out.resolve()==out and not out.exists() and not out.is_symlink())
    need(not (HERE/"judges.json").exists() and method==signature())
    waves=qualified()
    out.mkdir()
    (out/"private").mkdir()
    save(out/"reserved.json",dict(utc=adapter.now(),method=method))
    try:
        meter=adapter.runtime()
        def record(row):
            with (out/"feedback.jsonl").open("ab") as f:
                f.write(adapter.wire(row))
        def send(jobs):
            need(method==signature())
            return adapter.wave(meter,jobs,out/"requests.jsonl")
        with provenance.annotate(adapter,meter):
            result=run(waves,send,record)
        save(out/"judges.json",result)
        adapter.accounting(out/"requests.jsonl")
        need(method==signature())
        record_lock=dict(utc=adapter.now(),method=method,
                         outputs={k:digest((out/k).read_bytes()) for k in OUTPUTS})
        print("Lock",save(out/"judges.lock",record_lock),flush=True)
    except BaseException as exc:
        stop=dict(utc=adapter.now(),kind=type(exc).__name__,
                  lines=[line.lineno for line in traceback.extract_tb(exc.__traceback__)])
        save(out/"halted.json",stop)
        print("Stopped",stop,flush=True)
        raise SystemExit(1) from None


if __name__=="__main__":
    need(len(sys.argv)==3 and sys.argv[1]=="--author")
    dispatch(sys.argv[2])
