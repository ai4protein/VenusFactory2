"""Validate terminal operator reports without model, network or private receipts."""
from fractions import Fraction as Q
import json
import subprocess
import sys

import audit_operator_transfer as alternate
import audit_restore
import audit_successors
import operator_pilot as op
import operator_readout as readout
import operator_rules as core
import refit as f
import restoration
import successors
import validate_operator
from refit import require
from reader import wire


def compare(read):
    require(set(read["trees"])==set(read["values"]) | set(read["hybrids"]) and
            not (set(read["values"]) & set(read["hybrids"])),"program inventory")
    total = 0
    for key,tree in read["trees"].items():
        if key in read["values"]:
            panels = read["values"][key]
            require(set(panels)==set(core.CHECKS),"assignment controls")
        else:
            panels = {"full":read["hybrids"][key]}
        for condition,rows in panels.items():
            check = alternate.evaluate(tree,condition)
            for model in core.MODELS:
                for field in ("forced","audit","gain"):
                    require(check[model][field]==Q(rows[model]["values"][field]),"alternative score")
                    total += 1
    return total


def replay(report):
    checked = validate_operator.validate(report)
    require(checked["slots"]==39 and checked["rows"]==45 and checked["paths"]==9,"complete study")
    transfer = readout.transfer(report)
    n = compare(transfer)
    print("Verified 39 slots, 45 decisions, and",n,"exact transfer scores.",flush=True)
    judges = successors.analysis(report,transfer,audit_successors)
    paired = restoration.replay(report,audit_restore.audit(report))
    print("Verified matched successor votes and 450 follow-up decisions.",flush=True)
    return {"operator_readout":transfer,"successors":judges,"restoration":paired}


def verify():
    check = op.main("--replay")
    if check["stopped"]:
        for name in ("operator_readout","successors","restoration"):
            require(not (f.HERE/(name+".json")).exists(),"results after abort")
        print("Stopped campaign reproduced. No final analysis.")
        return
    for name,data in replay(check).items():
        require(wire(data)==f.read(f.HERE/(name+".json")),"changed "+name)


def tests():
    validate_operator.self_test()
    alternate.self_test()
    audit_restore.self_test()
    audit_successors.self_test()
    root = f.HERE.parents[2]
    # -S excludes installed packages. Insert only the application source.
    bootstrap = ("import sys,unittest;sys.path.insert(0,'src');"
                 "r=unittest.TextTestRunner().run(unittest.defaultTestLoader.discover("
                 "'tests/rsi',pattern='test_revision_monitor.py'));"
                 "sys.exit(0 if r.testsRun>=6 and r.wasSuccessful() else 1)")
    subprocess.run([sys.executable,"-B","-S","-c",bootstrap],cwd=root,check=True)


if __name__=="__main__":
    verify()
    tests()
