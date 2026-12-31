"""Transfer frozen ranking and decision programs without opening evaluation questions."""
import json
import os
from pathlib import Path
import sys

# NumPy loads masked arrays on the first unique call. No imports after the file guard.
import numpy.ma  # noqa: F401

import catalogue as c
import journal_scores as score
import method_order as m
import panels
from catalogue import HERE, PRIVATE, need, new, pack, read, sha

GROUPS=panels.p.GROUPS
DRAFTS=m.STUDY/"drafts.json"
ARCHIVE=m.STUDY/"writer_archive.lock"
WRITING=m.STUDY/"writing.lock"
TEACHING=m.STUDY/"teaching.lock"
FIT=m.STUDY/"questions_fit_00.json"
ORIGINAL=(m.STUDY/"responses.jsonl",m.STUDY/"batches.jsonl",DRAFTS,m.STUDY/"usage.json")
BASE="7a9bb78e87877880703b33bb241343ae00c4a36dc81a6e0d53011ded2c239769"
PROJECTION="7f16d31527689824ad827504f4f30883e11c0f862c76acf88e56245f398bf717"
SUPPORT="322aa7d597ee530c49ac330dd396470a6f0f2adb25a9fafbc2bd2914cfa9b219"
PLACEMENT="643bdd0b70d826ad459c5412bd6cbac2feac9017ee804cea910e018521d3c6c0"
OVERLAP="ba5dd3361b107af852edbabfea9544ea699471525aed7eb9bdc397195258dea9"
LOCK=HERE/"policy.lock"
LEDGER=HERE/"routes.lock"
VERIFIED=HERE/"routes_verified.lock"
QUESTIONS=HERE/"questions_support.json"
BLOCKS=tuple(range(12))
FILES=("POLICY.md","policy_flow.py","test_policy_flow.py","ANALYSIS.md","crossed.py",
       "placement.json","support.lock","questions_support.json","panels.py","panel_check.py","placement.py",
       "projection.lock","catalogue.py","method_order.py","test_method_order.py","METHOD_ORDER.md",
       "OVERLAP.md","overlap.json","journal_scores.py","test_journal_scores.py")
PRIOR=("decision_tracks.py","reference_walk.py","batch_walk.py","rank_data.py","verify_rank.py",
       "proposal_book.py","teaching.py","policy_contrasts.py","independent_score.py","outcome_data.py",
       "WRITERS.md","CONTROL.md","ANALYSIS.md")
OLD=(*(m.STUDY/k for k in PRIOR),m.d.MODULE/"audit_policy.py",m.STUDY.parent/"citation-feedback"/"transport.py")
HEAD=(ARCHIVE,WRITING,TEACHING,FIT,*ORIGINAL)
REPLAY=("scalar","all_fields","all_offsets")


def route(group,block):
    need(group in GROUPS and type(block) is int and block in BLOCKS)
    return HERE/f"route_{group}_{block:02}.json"


ROUTES=tuple(route(g,b) for g in GROUPS for b in BLOCKS)


def digest(paths):
    return {p.relative_to(HERE.parents[2]).as_posix():sha(read(p)) for p in paths}


def inspect(path):
    raw=read(path)
    obj=json.loads(raw)
    need(raw==pack(obj))
    return obj


def fixed():
    need(sha(read(WRITING))==BASE)
    protocol=inspect(WRITING)
    need(sha(read(TEACHING))==protocol["training"])
    training=inspect(TEACHING)
    need(training["files"]["docs/rsi/adaptive-audit/questions_fit_00.json"]==sha(read(FIT)))
    fit=inspect(FIT)
    need(fit["name"]=="fit" and len(fit["rows"])==training["size"]==12)
    ref=m.d.Reference(fit["rows"])
    need(ref.export()==training["reference"])
    return ref,fit["rows"]


def link(key):
    need(sha(read(ARCHIVE))==key)
    archive=inspect(ARCHIVE)
    need(archive["contract"]==BASE and archive["receipts"]==156)
    need(archive["public"]==digest(ORIGINAL))
    usage=inspect(ORIGINAL[-1])
    need(usage["overall"]["n"]==156 and usage["complete_metering"]==archive["metered"])
    need(sum(usage["overall"]["statuses"].values())==156)
    need(len(read(ORIGINAL[0]).splitlines())==156 and len(read(ORIGINAL[1]).splitlines())==104)
    ref,fit=fixed()
    drafts=inspect(DRAFTS)
    need(drafts["fixed"]==ref.export() and len(drafts["feedback"])==156)
    offers=m.t.programs(drafts)
    valid=sum(v is not None for seq in offers.values() for v in seq)
    shared=sum(offers[i,score.ARMS[0]][0] is not None for i in BLOCKS)
    need(valid-2*shared==usage["overall"]["statuses"]["valid"])
    return offers,ref,fit


def structure():
    need(sha(read(HERE/"projection.lock"))==PROJECTION and sha(read(HERE/"support.lock"))==SUPPORT)
    need(sha(read(HERE/"placement.json"))==PLACEMENT and sha(read(HERE/"overlap.json"))==OVERLAP)
    receipt=inspect(HERE/"support.lock")
    need(receipt["payload"]==sha(read(QUESTIONS)) and receipt["plan"]==PROJECTION)
    need(receipt["decisions"] is None and receipt["stage"]=="support")
    data=inspect(QUESTIONS)
    need(panels.check(data,"support")==receipt["questions"]==216)
    stats=inspect(HERE/"placement.json")["summary"]["strata"]
    for g,z in data.items():
        need(len(z)==stats[g]["histories"])
    return data


def manifest(key):
    link(key)
    data=structure()
    return dict(archive=key,writing=BASE,projection=PROJECTION,support=SUPPORT,
                files=c.hashes(FILES),external=digest((*HEAD,*OLD)),offsets=list(m.OFFSETS),
                histories={g:len(data[g]) for g in GROUPS},rows=m.t.COUNT,layout=list(m.t.slow.Step._fields))


def check(pin):
    need(sha(read(LOCK))==pin)
    doc=inspect(LOCK)
    need(doc==manifest(doc["archive"]))
    return doc


def verify_ledger(pin):
    doc=inspect(LEDGER)
    need(doc["plan"]==pin and doc["routes"]=={f.name:sha(read(f)) for f in ROUTES})
    return doc


def receipt(doc,ledger_hash):
    return dict(plan=doc["plan"],projection=PROJECTION,support=SUPPORT,routes=doc["routes"],
                checks=list(REPLAY),decision_ledger=ledger_hash)


def preconditions(pin,mode):
    need(mode in ("--choose","--repeat","--check"))
    base=check(pin)
    if mode=="--choose":
        need(not any(f.exists() for f in (*ROUTES,LEDGER,VERIFIED,HERE/"endpoint.lock",
                                         HERE/"questions_endpoint.json")))
    else:
        doc=verify_ledger(pin)
        if mode=="--repeat":
            need(not VERIFIED.exists() and not (HERE/"questions_endpoint.json").exists())
        else:
            need(inspect(VERIFIED)==receipt(doc,sha(read(LEDGER))))
    return base


def walk(offers,ref,fit,rows,group,pin,blocks,task):
    need(task in ("--choose","--repeat","--check") and tuple(blocks))
    bank=m.d.Support(rows)
    support=score.verify_rank.support(offers,ref,fit,rows,bank)
    outcomes={}
    for block in blocks:
        dest=route(group,block)
        z=m.runs(block,offers,ref,bank,scalar=task!="--choose")
        if task=="--choose":
            new(dest,m.encode(group,block,z,pin))
        saved=m.decode(inspect(dest),group,block,bank.n,pin)
        need(m.np.array_equal(z,saved))
        outcomes[dest.name]=sha(read(dest))
        print(group,block,task,"entries",z.size,flush=True)
    return outcomes,support


def run(pin,mode):
    doc=preconditions(pin,mode)
    offers,ref,fit=link(doc["archive"])
    data=structure()
    files={}
    checks={}
    for g in GROUPS:
        records,checks[g]=walk(offers,ref,fit,data[g],g,pin,BLOCKS,mode)
        files.update(records)
    result=dict(plan=pin,routes=files,ranks=checks)
    if mode=="--choose":
        new(LEDGER,result)
    need(verify_ledger(pin)==result)
    if mode!="--choose":
        obj=receipt(result,sha(read(LEDGER)))
        if mode=="--repeat":
            new(VERIFIED,obj)
        need(inspect(VERIFIED)==obj)
        print("verified",sha(read(VERIFIED)))
    else:
        print("recorded",sha(read(LEDGER)))


def guard(reads,writes):
    # Restrict new Python opens. The check catches accidental stage mixing.
    need(len(set(writes))==len(writes))
    allowed=set(reads)|set(writes)
    writable=set(writes)
    def rule(event,args):
        if event in ("socket.connect","socket.getaddrinfo","os.system","subprocess.Popen"):
            raise PermissionError("offline")
        if event=="open" and isinstance(args[0],(str,bytes,os.PathLike)):
            target=Path(os.path.abspath(os.fsdecode(args[0])))
            if target not in allowed:
                raise PermissionError("outside phase "+target.name)
            if args[2] & (os.O_CREAT|os.O_TRUNC|os.O_WRONLY|os.O_RDWR|os.O_APPEND):
                if target not in writable or not (args[2]&os.O_EXCL):
                    raise PermissionError("exclusive creation only")
    return rule


def permitted(mode):
    inputs=[*HEAD,*OLD,*(HERE/k for k in FILES)]
    outputs=[]
    if mode=="--plan":
        outputs=[LOCK]
    elif mode in ("--choose","--repeat","--check"):
        inputs.append(LOCK)
        if mode=="--choose":
            outputs=[*ROUTES,LEDGER]
        else:
            inputs.extend([*ROUTES,LEDGER])
            if mode=="--repeat":
                outputs=[VERIFIED]
            else:
                inputs.append(VERIFIED)
    else:
        raise ValueError("unknown decision stage")
    return inputs,outputs


def main(args):
    need(len(args)==2)
    op,pin=args
    rule=guard(*permitted(op))
    sys.addaudithook(rule)
    for f in (HERE/"questions_endpoint.json",HERE/"endpoint.lock",PRIVATE/"placement.json",
              m.STUDY/"effects.lock",m.STUDY/"questions_endpoint_00.json"):
        try:
            rule("open",(f,"r",os.O_RDONLY))
        except PermissionError:
            continue
        raise ValueError("phase isolation")
    if op=="--plan":
        need(not any(f.exists() for f in (*ROUTES,LEDGER,VERIFIED,HERE/"questions_endpoint.json")))
        new(LOCK,manifest(pin))
        print("policy",sha(read(LOCK)))
    else:
        run(pin,op)


if __name__=="__main__":
    main(sys.argv[1:])
