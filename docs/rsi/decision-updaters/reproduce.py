"""Reproduce from anonymous forecasts without access to literature, caches or a model."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest

from intake import HERE, EXPECTED, LEDGER, need, pack, digest, hashed, paired, url, walk

ROOT = HERE.parents[2]
LOCK = HERE/"release.lock"


def snapshot():
    entries = (HERE/"bundle.txt").read_text("ascii").splitlines()
    need(entries[0]=="docs/rsi/decision-updaters")
    files = {}
    for name in entries:
        path = ROOT/name
        need(path.exists() and path.resolve().is_relative_to(ROOT))
        sources = path.rglob("*") if path.is_dir() else (path,)
        for item in sources:
            if not item.is_file() or "__pycache__" in item.parts:
                continue
            if item==LOCK or item.name=="README.md":
                continue
            need(item.resolve().is_relative_to(ROOT))
            if item.suffix not in (".json",".jsonl",".txt",".py",".md",".lock"):
                continue
            files[item.relative_to(ROOT).as_posix()] = digest(item.read_bytes())
    return pack(files)


def tests():
    sys.path.insert(0,str(ROOT/"src"))
    suite = unittest.defaultTestLoader.discover(str(HERE))
    for name in ("decision_updater",):
        script = ROOT/"tests/rsi"/("test_"+name+".py")
        spec = importlib.util.spec_from_file_location("contract_"+name,script)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(module))
    result = unittest.TextTestRunner().run(suite)
    need(result.wasSuccessful() and not result.skipped)


def receipts():
    log = [json.loads(line) for line in LEDGER.read_bytes().splitlines()]
    chunks = paired(log)

    def read(span,index):
        rec = chunks[index-1]
        need(rec["request"]==hashed(url(span)) and rec["page"]==index)
        return rec["total"]

    end = log[-1]
    need(len(chunks)==walk(read)==end["slices"])
    need(end["stage"]=="complete" and end["state"]=="ok" and end["records"]==EXPECTED)
    import multiple
    rechecked = list(map(json.loads,multiple.NEW.read_bytes().splitlines()))
    projected = multiple.receipts(rechecked)
    need(end["eligible"]==10 and end["outside"]==1)
    for i,(row,(_,prior)) in enumerate(zip(projected,multiple.leaves(),strict=True),1):
        need(row["page"]==i and row["previous"]==prior["page"])
        need(row["total"]==prior["total"] and row["request"]==prior["request"])
    end = rechecked[-1]
    need(end["stage"]=="complete" and end["state"]=="ok" and end["records"]==EXPECTED)
    need(end["slices"]==len(projected) and sum(v["total"] for v in projected)==EXPECTED)
    need(sum(end["multiplicity"].values())==EXPECTED)
    info = json.loads((HERE/"flow.json").read_bytes())
    panel = json.loads((HERE/"development.json").read_bytes())
    need(info["panel"]==digest(pack(panel)) and info["articles"]==end["records"])
    for k in ("eligible","training","groups"):
        need(info[k]==end[k])
    need(info["available"]==end["later"] and info["waves"]==list(map(len,panel["waves"])))
    need(sum(info["waves"])==end["eligible"])
    need(panel["prior"]==[round(n*1000000/info["training"]) for n in info["positive_train"]])
    for k in range(2):
        values = [sum(sum(r[k][1][a:a+4]) for g in panel["waves"] for r in g) for a in range(0,16,4)]
        need(info["positive"][k]==values)
    print(end["slices"],"ranges,",end["records"],"records,",end["eligible"],"eligible groups")
    return info["panel"]


def main():
    need(sys.argv[1:] in ([],["--create"]))
    create = bool(sys.argv[1:])
    state = snapshot()
    if not create:
        need(state==LOCK.read_bytes())
    tests()
    pin = receipts()
    def verify(file,*args):
        subprocess.run([sys.executable,"-B","-S","-E","-W","error",file,"--check",*args],
                       check=True,cwd=HERE)
    verify("screen.py",pin)
    verify("learning.py",pin)
    status = json.loads((HERE/"support.json").read_bytes())
    complete = (HERE/"frozen.lock").exists()
    if complete:
        need(status["advance"])
        verify("assess.py")
    else:
        need(not status["advance"] and not any((HERE/n).exists() for n in (
            "programs.json","assessment.json","requests.jsonl","feedback.jsonl","attempts.jsonl")))
    verify("account_changes.py",pin)
    if complete:
        verify("exploratory.py",pin)
    need(snapshot()==state)
    if create:
        with LOCK.open("xb") as f:
            f.write(state)
    need(state==LOCK.read_bytes())
    print(digest(state))


if __name__=="__main__":
    main()
