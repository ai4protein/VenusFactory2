"""CLI for the training-only development experiment. No archive extraction."""
from datetime import UTC, datetime
from fractions import Fraction
import json
from pathlib import Path
import sys

import bench
import corpus
from agent.scientist.evidence_lab import review_adaptation

HERE = Path(__file__).resolve().parent


def inputs():
    files = [(HERE / name) for name in
             ("PLAN.md", "AMENDMENT.md", "corpus.py", "bench.py", "run_review.py")]
    files.append(Path(review_adaptation.__file__))
    return {p.name:corpus.digest(p.read_bytes().replace(b'\r\n', b'\n')) for p in files}


def encode(value):
    if isinstance(value,Fraction):
        return f"{value.numerator}/{value.denominator}"
    raise TypeError("Expecting rational scores")


def scaled(x):
    if isinstance(x,dict):
        return {k:scaled(v) for k,v in x.items()}
    if isinstance(x,list):
        return [scaled(v) for v in x]
    if type(x) is bool:
        return x
    if not isinstance(x,Fraction):
        raise TypeError("Unexpected score")
    return round(float(100*x/bench.DENOMINATOR),8)


def wire(obj):
    return (json.dumps(obj,sort_keys=True,separators=(",",":"),default=encode,allow_nan=False)+"\n").encode()


def decode(value):
    if isinstance(value,dict):
        return {k:decode(v) for k,v in value.items()}
    if isinstance(value,list):
        return [decode(v) for v in value]
    if type(value) is not str or len(value)>96:
        raise ValueError("Not a rational")
    return Fraction(value)


def validate(folds):
    modes = {x+s for x in corpus.LAYOUTS for s in ("","_reverse")}
    corpus.require(set(folds) == modes)
    for group in folds.values():
        corpus.require(isinstance(group,list) and len(group)==4)
        for f in group:
            corpus.require(set(f)=={"path","forward","backward"} and len(f["path"])==5)
            base = f["path"][0]
            corpus.require(base["full"]==base["constant"])
            corpus.require(base["origin"]==base["uniform"])
            for point in f["path"]:
                corpus.require(set(point)=={"full","constant","origin","pooled","blind","inner","lead","uniform"})
                for col in ("full","constant"):
                    corpus.require(isinstance(point[col],list) and len(point[col])==24)
                    corpus.require(all(abs(n)<=420 for n in point[col]))
                for col in ("origin","pooled","blind","inner","lead","uniform"):
                    corpus.require(type(point[col]) is Fraction and abs(point[col])<=420)
                corpus.require(point["inner"]==base["full"][0])
                corpus.require(point["uniform"]==base["uniform"] and point["lead"]==base["lead"])
            for order in ("forward","backward"):
                corpus.require(len(f[order])==3 and sum(f[order])==f["path"][-1]["full"][0]-base["full"][0])
    for mode in corpus.LAYOUTS:
        for direct,reverse in zip(folds[mode],folds[mode+"_reverse"],strict=True):
            corpus.require(direct["path"][0]["uniform"] == -reverse["path"][0]["uniform"])


def recalculate(blob):
    payload = json.loads(blob)
    corpus.require(set(payload)=={'zip','sources','folds','per100'})
    corpus.require(wire(payload)==blob and payload["zip"]==corpus.ZIP)
    corpus.require(payload["sources"]==inputs())
    folds = decode(payload["folds"])
    corpus.require(wire(folds)==wire(payload["folds"]))
    validate(folds)
    result = bench.summarize(folds)
    corpus.require(wire(scaled(result))==wire(payload["per100"]))
    return payload["per100"]


def run(folder):
    folder.mkdir(parents=True, exist_ok=True)
    source = inputs()

    def log(status, **extra):
        entry = dict(utc=datetime.now(UTC).isoformat(), status=status, sources=source,
                     expected_zip=corpus.ZIP, **extra)
        with (folder/"attempts.jsonl").open("a",encoding="utf8",newline="\n") as fp:
            print(json.dumps(entry,sort_keys=True),file=fp)
        print(status,*extra.values(),flush=True)

    step = "download"
    log("start")
    try:
        rows = corpus.fetch()
        step = "original"
        records = corpus.verified(rows)
        del rows
        log("original matched")
        folds = {}
        for mode in corpus.LAYOUTS:
            for reverse in (False, True):
                step = mode + ("_reverse" if reverse else "")
                folds[step] = bench.evaluate(corpus.layout(records,mode,reverse))
                log("complete", layout=step)
        step = "recount"
        summary = scaled(bench.summarize(folds))
        data = wire(dict(zip=corpus.ZIP, sources=source, folds=folds, per100=summary))
        corpus.require(recalculate(data)==summary)
        key = corpus.digest(data)
        path = folder/("review-"+key[:12]+".json")
        if path.exists():
            corpus.require(path.read_bytes()==data)
        else:
            with path.open("xb") as fp:
                fp.write(data)
        log("verified",result=key)
    except Exception as exc:
        line = exc.__traceback__
        while line.tb_next:
            line = line.tb_next
        log("failed",stage=step,error=type(exc).__name__,line=line.tb_lineno)
        raise SystemExit(1) from None


if __name__ == "__main__":
    if len(sys.argv)!=3 or sys.argv[1] not in ("compute","check"):
        raise SystemExit("Use compute OUTPUT_DIRECTORY or check AGGREGATE_FILE")
    if sys.argv[1]=="compute":
        run(Path(sys.argv[2]))
    else:
        data = Path(sys.argv[2]).read_bytes()
        print("development signal",recalculate(data)["signal"],corpus.digest(data))
