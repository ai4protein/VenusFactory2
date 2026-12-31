"""Offline verification of the numerical transfer archive in separate processes."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
OUT=HERE/"release.lock"
DRAFTS=ROOT/"docs/rsi/adaptive-audit"
CONTRACT="7a9bb78e87877880703b33bb241343ae00c4a36dc81a6e0d53011ded2c239769"
SUBSET="322aa7d597ee530c49ac330dd396470a6f0f2adb25a9fafbc2bd2914cfa9b219"
IDENTITIES="643bdd0b70d826ad459c5412bd6cbac2feac9017ee804cea910e018521d3c6c0"
PROJECTION="7f16d31527689824ad827504f4f30883e11c0f862c76acf88e56245f398bf717"
RELATED=("writer_archive.lock","writing.lock","teaching.lock","questions_fit_00.json","responses.jsonl",
         "batches.jsonl","drafts.json","usage.json","decision_tracks.py","reference_walk.py","batch_walk.py",
         "rank_data.py","verify_rank.py","proposal_book.py","teaching.py","policy_contrasts.py",
         "independent_score.py","outcome_data.py","WRITERS.md","CONTROL.md","ANALYSIS.md")
LINKED=tuple(sorted([*("docs/rsi/adaptive-audit/"+k for k in RELATED),
                     "docs/rsi/citation-feedback/transport.py","src/agent/scientist/evidence_lab/audit_policy.py"]))
CASES=tuple(f"route_{s}_{b:02}.json" for s in ("proteomics","classes") for b in range(12))
OUTCOMES=("paired.json","estimates.json","by_position.csv","controller.csv","errors.csv","steps.csv","sensitivity.csv")
LOGS=("calendar","frame","abstracts","scope","admission","format","edition","corpus")
FIXED=(*CASES,*OUTCOMES,*(k+".json" for k in LOGS),*(k+".jsonl" for k in LOGS),
       *(k+".lock" for k in LOGS if k!="format"),"reservation.lock","identity_scan.json","identity_scan.lock",
       "exclusions.json","exclusions.lock","placement.json","placement.lock","draws.lock","projection.lock",
       "overlap.json","questions_support.json","support.lock","policy.lock","routes.lock","routes_verified.lock",
       "evaluation.lock","possibility.json","coefficients.json","questions_endpoint.json","endpoint.lock",
       "transfer.lock","verify_transfer.py","RELEASE.md","test_verify_transfer.py",
       "independent_tables.py","independent_paths.py","readback.py","verify_possibility.py","interval_check.py",
       "READBACK.md","OVERLAP.md","CHECKS.md")


def must(ok):
    if not ok:
        raise ValueError("transfer archive mismatch")


def secure(blob):
    return sha256(blob).hexdigest()


def seal(obj):
    return (json.dumps(obj,ensure_ascii=True,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def data(path,pin=None):
    must(path.resolve()==path and path.is_file() and 0<path.stat().st_size<6000000)
    blob=path.read_bytes()
    must(pin is None or secure(blob)==pin)
    return blob


def read(path,pin=None):
    blob=data(path,pin)
    obj=json.loads(blob)
    must(seal(obj)==blob)
    return obj


def digest(name):
    return secure(data(HERE/name))


def commands(policy,assessment,transfer,ceiling):
    must(all(re.fullmatch("[0-9a-f]{64}",v) for v in (policy,assessment,transfer,ceiling)))
    return [
        ["policy_flow.py","--check",policy],
        ["possibility.py","--verify",assessment],
        ["evaluate.py","--verify",assessment],
        ["readback.py","score",transfer],
        ["interval_check.py","score",transfer],
        ["verify_possibility.py","score",ceiling,transfer],
    ]


def inventory(final,limit):
    must(not (ROOT/"SIMULATION.txt").exists() and not (DRAFTS/"SYNTHETIC.txt").exists())
    result=read(HERE/"transfer.lock",final)
    certainty=read(HERE/"possibility.json",limit)
    evaluation=read(HERE/"evaluation.lock",result["plan"])
    rules=read(HERE/"policy.lock",evaluation["policy"])
    source=read(DRAFTS/"writer_archive.lock",rules["archive"])
    proof=read(HERE/"routes_verified.lock",result["decisions"])
    must(evaluation["decisions"]==result["decisions"] and evaluation["writer_archive"]==rules["archive"])
    must(proof["plan"]==evaluation["policy"] and rules["support"]==SUBSET)
    must(rules["projection"]==PROJECTION and certainty["plan"]==result["plan"])
    must(source["receipts"]==156 and source["contract"]==rules["writing"]==CONTRACT)
    linked={p:secure(data(ROOT/p)) for p in LINKED}
    must(linked==rules["external"] and linked["docs/rsi/adaptive-audit/writing.lock"]==CONTRACT)
    must(digest("placement.json")==IDENTITIES and digest("projection.lock")==PROJECTION)
    must(digest("support.lock")==SUBSET and digest("endpoint.lock")==result["endpoint"])
    must(sorted(result["outputs"])==sorted(OUTCOMES) and sorted(proof["routes"])==sorted(CASES))
    entries=set(FIXED)
    mappings=[rules["files"],evaluation["files"],result["outputs"],certainty["files"],proof["routes"]]
    for mapping in mappings:
        must(all(re.fullmatch("[A-Za-z_0-9-]+[.](py|md|lock|json|jsonl|csv)",k) for k in mapping))
        entries.update(mapping)
    source_names=sorted(p.name for p in HERE.iterdir() if p.suffix in (".py",".md") and
                        p.name not in ("RESULTS.md","README.md","REVIEW.md"))
    must(all(re.fullmatch("[A-Za-z0-9_-]+[.](md|py)",name) for name in source_names))
    entries.update(source_names)
    files={p:digest(p) for p in sorted(entries)}
    for mapping in mappings:
        must(all(files[k]==digest_value for k,digest_value in mapping.items()))
    must(files["coefficients.json"]==certainty["counts"])
    return dict(transfer=final,possibility=limit,writing=CONTRACT,external=linked,files=files,
                verification=commands(evaluation["policy"],result["plan"],final,limit))


def execute(calls):
    env={k:v for k,v in os.environ.items() if k.upper() in {
        "PATH","TEMP","TMP","SYSTEMROOT","WINDIR","PYTHONPATH","VIRTUAL_ENV","LD_LIBRARY_PATH"}}
    env.update(OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",OMP_NUM_THREADS="1")
    for i,call in enumerate(calls,1):
        print("stage",i,call[0],flush=True)
        opts=["-S"] if sys.flags.no_site or call[0] in ("readback.py","verify_possibility.py") else []
        subprocess.run([sys.executable,"-B","-W","error","-X","utf8",*opts,"-u",*call],env=env,
                       stdin=subprocess.DEVNULL,cwd=HERE,check=True)


def main(args):
    must(args and args[0] in ("--record","--check","--inventory"))
    if args[0]=="--record":
        must(len(args)==3 and not OUT.exists() and OUT.resolve()==OUT)
        manifest=inventory(*args[1:])
    else:
        must(len(args)==2)
        manifest=read(OUT,args[1])
        must(manifest==inventory(manifest["transfer"],manifest["possibility"]))
    if args[0]!="--inventory":
        execute(manifest["verification"])
        must(inventory(manifest["transfer"],manifest["possibility"])==manifest)
    if args[0]=="--record":
        with OUT.open("xb") as file:
            file.write(seal(manifest))
    must(data(OUT)==seal(manifest))
    print(args[0],"local",len(manifest["files"]),"associated",len(manifest["external"]),
          "sha256",secure(data(OUT)))


if __name__=="__main__":
    main(sys.argv[1:])
