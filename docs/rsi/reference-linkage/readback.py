"""Read from numerical questions through point estimates without importing the study engine."""
from collections import Counter
import csv
from fractions import Fraction as F
import io
import json
from pathlib import Path
import re
import sys

import independent_paths as rows
import independent_tables as test
from independent_paths import ARMS, METHODS, ONE, TOPICS, h, require

ROOT=Path(__file__).resolve().parent
WRITER=ROOT.parent/"adaptive-audit"
SIZES={"proteomics":(10,20),"classes":(8,16)}
FILES={"estimates.json","paired.json","by_position.csv","steps.csv","controller.csv","errors.csv","sensitivity.csv"}
COMMANDS=("score","simulated")


def checked(path,signature=None):
    require(path.resolve()==path and path.is_file() and path.stat().st_size<6000000)
    raw=path.read_bytes()
    if signature is not None:
        require(h(raw)==signature,"content: "+path.name)
    return raw


def obj(path,signature=None):
    raw=checked(path,signature)
    result=json.loads(raw)
    require(rows.key(result)==h(raw))
    return result


def evidence(pin,simulation):
    require(simulation==((ROOT.parents[2]/"SIMULATION.txt").is_file()))
    receipt=obj(ROOT/"transfer.lock",pin)
    require(set(receipt["outputs"])==FILES)
    plan=obj(ROOT/"evaluation.lock",receipt["plan"])
    code=obj(ROOT/"policy.lock",plan["policy"])
    proof=obj(ROOT/"routes_verified.lock",plan["decisions"])
    require(plan["decisions"]==receipt["decisions"] and proof["plan"]==plan["policy"])
    require(len(proof["routes"])==24 and proof["checks"]==["scalar","all_fields","all_offsets"])
    source=obj(WRITER/"writer_archive.lock",plan["writer_archive"])
    require(code["archive"]==plan["writer_archive"] and source["receipts"]==156)
    sha=source["public"]["docs/rsi/adaptive-audit/drafts.json"]
    drafts=obj(WRITER/"drafts.json",sha)
    fixed=tuple(drafts["fixed"][k]["rank"] for k in METHODS)
    require(fixed[0]==rows.BASELINE["rank"])
    offers={(r["block"],r["arm"]):r["offers"] for r in drafts["series"]}
    require(len(offers)==len(drafts["series"])==36)
    for b in range(12):
        require(offers[b,ARMS[0]][0]==offers[b,ARMS[1]][0]==offers[b,ARMS[2]][0])
    support=obj(ROOT/"support.lock",plan["support"])
    held=obj(ROOT/"endpoint.lock",receipt["endpoint"])
    require(support["plan"]==held["plan"]==plan["projection"])
    require(support["decisions"] is None and held["decisions"]==plan["decisions"])
    x=obj(ROOT/"questions_support.json",support["payload"])
    y=obj(ROOT/"questions_endpoint.json",held["payload"])
    require((sum(len(v["held"]) for g in TOPICS for v in y[g]),sorted(x),sorted(y))==
            (109,sorted(TOPICS),sorted(TOPICS)))
    flags=obj(ROOT/"overlap.json",plan["files"]["overlap.json"])["flags"]
    require({g:(len(x[g]),len(y[g])) for g in TOPICS}==SIZES)
    require(all(flags[g]["quota"]==[len(v["held"]) for v in y[g]] for g in TOPICS))
    return receipt,plan["policy"],proof,offers,fixed,x,y,flags


def tab(raw):
    reader=csv.DictReader(io.StringIO(raw.decode()))
    result=list(reader)
    require(reader.fieldnames and len(reader.fieldnames)==len(set(reader.fieldnames)))
    require(all(None not in row and None not in row.values() for row in result))
    return result


def one(rows,k,v):
    require(k not in rows)
    rows[k]=v


def split(tables):
    pos={}
    for row in tab(tables["by_position.csv"]):
        key=row.pop("topic"),int(row.pop("block")),int(row.pop("offset")),row.pop("arm"),int(row.pop("generation"))
        one(pos,key,{k:int(v) for k,v in row.items()})
    control={}
    for row in tab(tables["controller.csv"]):
        key=row["topic"],int(row["block"]),row["arm"],int(row["history"]),int(row["generation"])
        one(control,key,row)
    errors={}
    for row in tab(tables["errors.csv"]):
        key=row.pop("topic"),int(row.pop("block")),row.pop("arm"),int(row.pop("generation")),row.pop("unit")
        one(errors,key,{k:int(v) for k,v in row.items()})
    changes={}
    for row in tab(tables["sensitivity.csv"]):
        parts=[F(int(row[k+"_num"]),int(row[k+"_den"])) for k in ("full","restricted","change")]
        one(changes,(row["contrast"],row["scope"]),(*parts,int(row["sign_change"])))
    require([len(x) for x in (pos,control,errors,changes)]==[2592,3240,720,102])
    return pos,control,errors,changes


def decisions(g,b,events,table,errors,data,offers):
    totals={}
    by_journal=0
    for (arm,index,step),(trace,utility,failed) in events.items():
        r=table[g,b,arm,index,step]
        require(trace==tuple(int(r[name]) for name in rows.LAYOUT))
        require(utility==[None if not r[n] else int(r[n]) for n in ("keep_score","offer_score","previous_score")])
        state="failed" if failed else ("unchanged" if utility[1] is None else "valid")
        require(r["offer_status"]==state)
        truth=utility[trace[8]]
        best=max(v for v in utility if v is not None)
        require(int(r["change"])==truth-utility[0] and int(r["loss"])==best-truth)
        require(int(r["denominator"])==data.j*ONE and int(r["best_count"])==utility.count(best))
        key=(g,b,arm,step)
        test.count(totals.setdefault((*key,"decision"),Counter()),trace,utility,failed)
        methods=rows.family(offers[arm])
        arrays=[data.utility(methods[q]["rank"]) if q>=0 else [None]*data.j for q in trace[1:4]]
        for values in zip(*arrays,strict=True):
            test.count(totals.setdefault((*key,"journal"),Counter()),trace,values,failed)
            by_journal+=1
    for k,z in totals.items():
        z["utility_denominator"]=ONE*(data.j if k[-1]=="decision" else 1)
        require(z==Counter(errors[k]),"opportunity counts")
    return len(events),by_journal


def trajectories(pos,raw):
    found=set()
    for row in tab(raw):
        group,level,arm,measure=(row[k] for k in ("topic","offset","arm","measure"))
        gen=int(row["generation"])
        key=(group,level,arm,measure,gen)
        require(group in (*TOPICS,"pooled") and arm in ARMS and gen in range(6))
        require(measure in ("judge","draft","native","benefit") and key not in found)
        require(level in ("balanced","0","1","2","3","4","5"))
        found.add(key)
        def average(t):
            pieces=[]
            for g in TOPICS:
                if group not in (g,"pooled"):
                    continue
                for k in range(6):
                    if level not in ("balanced",str(k)):
                        continue
                    for b in range(12):
                        v=pos[g,b,k,arm,t]
                        pieces.append(F(v[measure],v["denominator"]))
            return sum(pieces)/len(pieces)
        value=average(gen)
        require(F(int(row["value_num"]),int(row["value_den"]))==value)
        if gen==0:
            require(row["delta_num"]==row["delta_den"]=="")
        else:
            require(value-average(gen-1)==F(int(row["delta_num"]),int(row["delta_den"])))
    require(len(found)==1512)


def verify(pin,simulation=False):
    receipt,rule,paths,drafts,fixed,x,y,flags=evidence(pin,simulation)
    tables={k:checked(ROOT/k,v) for k,v in receipt["outputs"].items()}
    paired=json.loads(tables["paired.json"])
    result=json.loads(tables["estimates.json"])
    position,choices,errors,strict=split(tables)
    total=pc=jc=0
    for g in TOPICS:
        data=rows.Data(y[g],x[g])
        require(len(paired["values"][g])==34)
        for v in paired["values"][g]:
            require(len(v)==12 and all(len(t)==data.h and all(len(a)==data.j for a in t) for t in v))
        for b in range(12):
            name=f"route_{g}_{b:02}.json"
            entry=obj(ROOT/name,paths["routes"][name])
            offers={a:drafts[b,a] for a in ARMS}
            vectors=[]
            for k,(v,native) in enumerate(rows.block_data(data,entry,g,b,rule,offers,fixed)):
                test.positioning(v,position,g,b,k,data.h,data.j)
                vectors.append(v)
            total+=test.reduce(vectors,paired,g,b,data.h,data.j)
            p,j=decisions(g,b,native,choices,errors,data,offers)
            pc+=p
            jc+=j
        print("checked",g,"histories",data.h,"journals",data.j,flush=True)
    require((total,pc,jc)==(133824,3240,59040))
    require(receipt["counts"]==dict(choices=pc,journal_comparisons=jc,contrasts=34))
    trajectories(position,tables["steps.csv"])
    signs=test.check_points(paired,result,flags,strict)
    print("simulated" if simulation else "transfer","observations",total,"choices",pc,
          "comparisons",jc,"trajectories",1512,"sensitivity sign changes",dict(signs))


if __name__=="__main__":
    require(len(sys.argv)==3 and sys.argv[1] in COMMANDS and re.fullmatch("[0-9a-f]{64}",sys.argv[2]))
    verify(sys.argv[2],sys.argv[1]=="simulated")
