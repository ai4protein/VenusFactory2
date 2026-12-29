"""Byte-for-byte local verification. No model request or access to the private source cache."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest

from survey import HERE, BINS, LO, HI, digest, hashed, need, pack, url
from sample import LEDGER, TOTAL, replay, read_log

ROOT=HERE.parents[2]
LOCK=HERE/"release.lock"


def manifest():
    paths=(HERE/"bundle.txt").read_text("ascii").splitlines()
    need(paths[0]==HERE.relative_to(ROOT).as_posix())
    result={}
    for name in paths:
        item=ROOT/name
        need(item.exists() and item.resolve().is_relative_to(ROOT))
        for path in item.rglob("*") if item.is_dir() else (item,):
            if not path.is_file() or "__pycache__" in path.parts or path==LOCK or path.name=="README.md":
                continue
            if path.suffix in (".py",".json",".jsonl",".txt",".md",".lock"):
                need(path.resolve().is_relative_to(ROOT))
                result[path.relative_to(ROOT).as_posix()]=digest(path.read_bytes())
    return pack(result)


def tests():
    sys.path.insert(0,str(ROOT/"src"))
    suite=unittest.defaultTestLoader.discover(str(HERE))
    spec=importlib.util.spec_from_file_location("judge_tests",ROOT/"tests/rsi/test_program_judge.py")
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(mod))
    r=unittest.TextTestRunner().run(suite)
    need(r.wasSuccessful() and not r.skipped)


def verify_source():
    calls=list(map(json.loads,BINS.read_bytes().splitlines()))
    need(len(calls)==1 and calls[0]["request"]==hashed(url((LO,HI))))
    need(calls[0]["total"]==TOTAL and calls[0]["state"]=="ok" and calls[0]["http"]==200)
    prefix=b"".join(LEDGER.read_bytes().splitlines(keepends=True)[:98])
    need(digest(prefix)=="9111b307ac733f9fe27f7150f8a1b56892f2a92b886d54efcfe60a488af890e4")
    roster=replay(read_log())
    import project
    flow=json.loads(project.FLOW.read_bytes())
    need(flow["eligible"]==roster["eligible"] and flow["training"]==roster["train"])
    need(flow["groups"]==roster["groups"] and flow["support"]==flow["eligible"]//5)
    counts=[0]*8
    for i in range(flow["eligible"]-flow["support"]):
        counts[i%8]+=1
    panel=project.load()
    need(counts==flow["sizes"] and list(map(len,panel["waves"]))==counts[:4])
    need(len(panel["support"])==flow["support"] and len(panel["prior"])==2)
    journals=panel["support"]+[j for group in panel["waves"] for j in group]
    for j in journals:
        need(len(j)==2)
        for p,y in j:
            need(len(p)==len(y)==20 and all(type(v) is int and v in (0,1) for v in y))
            need(all(type(z) is int and 0<=z<=1000000 for z in p))
    print(roster["records"],roster["eligible"],counts)


def verify():
    verify_source()
    def run(name):
        subprocess.run([sys.executable,"-B","-E","-S","-W","error",name,"--check"],check=True,cwd=HERE)
    run("menu.py")
    run("feasibility.py")
    import authors
    ok=json.loads((HERE/"qualification.json").read_bytes())["advance"]
    if ok:
        programs,usage=authors.verify()
        ok=authors.complete(usage)
    else:
        need(not any((HERE/f).exists() for f in (*authors.OUTPUTS,"judges.lock")))
    if ok:
        run("evaluation.py")
    else:
        need(not any((HERE/f).exists() for f in ("decisions.json","evaluation.json","result.json")))
    print("evaluation",ok)


if __name__=="__main__":
    need(sys.argv[1:] in ([],["--create"]))
    before=manifest()
    if not sys.argv[1:]:
        need(before==LOCK.read_bytes())
    tests()
    verify()
    need(before==manifest())
    if sys.argv[1:]:
        with LOCK.open("xb") as f:
            f.write(before)
    need(before==LOCK.read_bytes())
    print(digest(before))
