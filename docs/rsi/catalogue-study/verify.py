"""Check support and source accounting from public totals alone."""
from collections import Counter
from datetime import datetime
from fractions import Fraction
import json
from math import ceil
import re
import subprocess
import sys

import citation_frame as frame
import citation_budget
from citation_frame import check


def audit(data):
    pending = None
    previous = None
    completed = {}
    errors = Counter()
    for event in data["receipts"]:
        current = datetime.fromisoformat(event["utc"])
        check(current.tzinfo and (previous is None or current>=previous), "event order")
        previous = current
        kind = event["kind"]
        check(kind in frame.KINDS and kind not in completed, "source")
        status = event["event"]
        if status == "request":
            check(pending is None and event["source"] ==
                  frame.SIFTS+kind+"/pdb_pubmed."+kind+".gz", "request sequence")
            pending = kind
        elif status=="transport":
            check(pending is None, "in-flight retry")
        else:
            check(pending==kind, "unmatched response")
            pending = None
            if status=="failure":
                errors[event["error"]] += 1
            else:
                check(status=="complete", "unexpected event")
                check(event["size"]>0 and all(re.fullmatch("[0-9a-f]{64}",event[k])
                      for k in ("release","projection","sha256")), "digest")
                check(event["counts"]["rows"]>=event["counts"]["matched_rows"]>=
                      event["pairs"]==data["links"], "match counts")
                completed[kind] = event
    check(pending is None and set(completed)==set(frame.KINDS), "unfinished extraction")
    check(completed["csv"]["sha256"]!=completed["tsv"]["sha256"], "same source bytes")
    check(data["tied_dates"]==sum(r["same_date"] for r in data["batches"]) and
          all(not r["same_date"] for r in data["batches"] if not r["batch"]), "boundary count")

    minimum = total = 0
    for r in data["batches"]:
        n,k,m = r["n"],r["quota"],r["m"]
        check(k==n//5 and k>0, "quota")
        minimum += ceil(Fraction(n,k))
        total += k
        # Each selected set contains between zero and k hits.
        feasible = [h for h in range(k+1) if h<=m and k-h<=n-m]
        check((min(feasible),max(feasible))==(r["worst"],r["best"]), "attainable range")
        expected = sum(Fraction(m,n) for _ in range(k))
        check(r["enough"]==(m>=2 and n-m>=2 and min(expected-min(feasible),
              max(feasible)-expected)>=1), "support")
    check(data["hits"]>=minimum or not data["proceed"], "unattainable")
    return dict(required=minimum,quota=total,hits=data["hits"],errors=dict(errors))


def read():
    return json.loads((frame.HERE/"coverage.json").read_bytes())


def main():
    report = read()
    citation_budget.verify(report)
    print(audit(report), flush=True)
    if sys.argv[1:]==["--local"]:
        check(citation_budget.run()==report,"private reconstruction")
        print("Matched the fixed membership and both private projections.")
    else:
        check(not sys.argv[1:],"unsupported option")
    subprocess.run([sys.executable,"-B","-S","-m","unittest","discover"],
                   cwd=frame.HERE, check=True)


if __name__=="__main__":
    main()
