"""Reproduce from anonymous rankings without access to literature, caches or a model."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest

from collect import HERE, need, pack, digest
from ranged import (DATES, SIZE, LEDGER, expression, hashed, paired, split, spans, url)

ROOT = HERE.parents[2]
LOCK = HERE/"release.lock"


def snapshot():
    entries = (HERE/"bundle.txt").read_text("ascii").splitlines()
    need(entries[0]=="docs/rsi/program-audits")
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
    for name in ("revision_calibration","program_audit"):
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
    number = 0
    def visit(span):
        nonlocal number
        row = chunks[number]
        number += 1
        need(row["page"]==number and row["month"]==span[0].month)
        need(row["request"]==hashed(url(expression(span))))
        count = row["total"]
        need(row["records"]==min(count,SIZE) and count>=0)
        if count>SIZE:
            need(sum(visit(part) for part in split(span))==count)
        return count
    totals = {str(m):sum(visit(span) for span in spans(m)) for m in DATES}
    end = log[-1]
    need(end["stage"]=="complete" and end["state"]=="ok")
    need(len(chunks)==number==end["slices"])
    need(end["monthly"]==totals and end["records"]==sum(totals.values()))
    flow = json.loads((HERE/"flow.json").read_bytes())
    need(flow["training"]==end["training"] and flow["blocks"]*24+flow["tail"]==end["later"])
    need(flow["blocks"]==sum(int(k)*v for k,v in end["capacities"].items()))
    need(flow["journals"]==sum(v for k,v in end["capacities"].items() if int(k)))
    need(flow["capacity"]==max(map(int,end["capacities"])))
    print(number,"ranges,",end["records"],"records,",flow["blocks"],"blocks")


def main():
    need(sys.argv[1:] in ([],["--create"]))
    create = bool(sys.argv[1:])
    state = snapshot()
    if not create:
        need(state==LOCK.read_bytes())
    tests()
    receipts()
    subprocess.run([sys.executable,"-B","-S","-E","-W","error","replay.py","--check"],
                   check=True,cwd=HERE)
    subprocess.run([sys.executable,"-B","-S","-E","-W","error","diagnose.py","--check"],
                   check=True,cwd=HERE)
    need(snapshot()==state)
    if create:
        with LOCK.open("xb") as f:
            f.write(state)
    need(state==LOCK.read_bytes())
    print(digest(state))


if __name__=="__main__":
    main()
