"""Evaluate committed transfer traces after the independent scalar review."""
import sys

import numpy.random

import policy_flow as f
import transfer_tables as tables
from catalogue import HERE, need, new, pack, read, sha

s=tables.s
np=s.np
LOCK=HERE/"evaluation.lock"
REPORT=HERE/"transfer.lock"
END=HERE/"endpoint.lock"
DATA=HERE/"questions_endpoint.json"
FILES=("EVALUATION.md","evaluate.py","test_evaluate.py","transfer_tables.py","test_transfer_tables.py",
       "journal_scores.py","test_journal_scores.py","crossed.py","test_crossed.py",
       "projection.lock","support.lock","policy_flow.py","method_order.py","ANALYSIS.md","OVERLAP.md",
       "overlap.json","PROJECTION.md","panels.py","placement.json","catalogue.py","POLICY.md")
TABLES=("paired.json","estimates.json","by_position.csv","controller.csv","errors.csv","steps.csv","sensitivity.csv")


def conditions(policy_key):
    doc=f.check(policy_key)
    ledger=f.verify_ledger(policy_key)
    parsed=f.inspect(f.VERIFIED)
    need(parsed==f.receipt(ledger,sha(read(f.LEDGER))))
    return dict(policy=policy_key,writer_archive=doc["archive"],support=f.SUPPORT,projection=f.PROJECTION,
                decisions=sha(read(f.VERIFIED)),files=f.c.hashes(FILES),tables=list(TABLES))


def panels():
    obj=f.inspect(END)
    need(obj["plan"]==f.PROJECTION and obj["stage"]=="endpoint" and obj["decisions"]==sha(read(f.VERIFIED)))
    need(obj["payload"]==sha(read(DATA)) and obj["seed"]==f.inspect(HERE/"projection.lock")["seeds"]["endpoint"])
    data=f.inspect(DATA)
    need(f.panels.check(data,"endpoint")==obj["questions"]==109 and obj["reviews"]==36)
    flags=f.inspect(HERE/"overlap.json")["flags"]
    for g in f.GROUPS:
        info=f.inspect(HERE/"placement.json")["summary"]["strata"][g]
        need(len(data[g])==info["evaluation"] and len(flags[g]["journal"])==len(data[g]))
        need([len(r["held"]) for r in data[g]]==flags[g]["quota"])
        need(sum(flags[g]["journal"])==info["held_prior"])
    return data,flags


def process(choices,ref,data,sizes,flags,loader,recount=False):
    arrays,position,decisions,errors={},[],[],[]
    for g in f.GROUPS:
        held=s.Held(data[g],sizes[g])
        pairs=[]
        for block in f.BLOCKS:
            z=loader(g,block,held.h)
            _,offsets,values,stats,rows=s.evaluate(choices,block,ref,held,z,recount)
            for k,v in enumerate(offsets):
                tables.means(position,v,held.n*s.UNIT,block,k,g)
            pairs.append(values)
            errors.extend(tables.error_rows(stats,g,block,held.j))
            decisions.extend((g,block,*row) for row in rows)
            print("recount" if recount else "computed",g,block,"distinct choices",len(rows),flush=True)
        arrays[g]=np.stack(pairs,axis=1)
    numeric=tables.summarize(arrays,position,decisions,errors,flags)
    need(set(numeric)==set(TABLES))
    total=sum(sizes[g]*len(data[g]) for g in f.GROUPS)*12*3*5
    return numeric,dict(choices=len(decisions),journal_comparisons=total,contrasts=34)


def report(pin,check):
    need(sha(read(LOCK))==pin)
    doc=f.inspect(LOCK)
    need(doc==conditions(doc["policy"]))
    data,flags=panels()
    offers,ref,_=f.link(doc["writer_archive"])
    counts=f.inspect(f.LOCK)["histories"]
    if not check:
        need(not any((HERE/k).exists() for k in TABLES) and not REPORT.exists())
    def load(group,block,h):
        return f.m.decode(f.inspect(f.route(group,block)),group,block,h,doc["policy"])
    output,size=process(offers,ref,data,counts,flags,load,check)
    need(size==dict(choices=3240,journal_comparisons=59040,contrasts=34))
    ledger=dict(plan=pin,endpoint=sha(read(END)),decisions=doc["decisions"],counts=size,
                outputs={name:sha(blob) for name,blob in output.items()})
    for name,blob in output.items():
        need(len(blob)<6000000 and b"\r" not in blob)
        path=HERE/name
        if not check:
            with path.open("xb") as stream:
                need(stream.write(blob)==len(blob))
        need(read(path)==blob)
    if not check:
        new(REPORT,ledger)
    need(f.inspect(REPORT)==ledger)
    print("transfer",sha(read(REPORT)),size)


def permitted(op):
    inputs,_=f.permitted("--check")
    inputs=sorted(set(inputs)|{HERE/k for k in FILES})
    if op=="--plan":
        return inputs,[LOCK]
    outputs=[*(HERE/k for k in TABLES),REPORT]
    need(op in ("--score","--verify"))
    inputs.extend([LOCK,END,DATA])
    return (inputs,outputs) if op=="--score" else (inputs+outputs,[])


def main(args):
    need(len(args)==2)
    op,pin=args
    sys.addaudithook(f.guard(*permitted(op)))
    if op=="--plan":
        need(not any(f.exists() for f in (DATA,END,LOCK,REPORT)))
        new(LOCK,conditions(pin))
        print("evaluation",sha(read(LOCK)))
    else:
        report(pin,op=="--verify")


if __name__=="__main__":
    main(sys.argv[1:])
