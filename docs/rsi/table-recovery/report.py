"""Feasibility and paired support, measured in distinct papers."""
from collections import Counter
import json
from pathlib import Path
import sys
from passages import LABELS,sha
from screen import ROOT,need,pack


def report(data):
    rows=data["documents"]
    n=len(rows)
    counts=Counter(data["articles"])
    need(sum(counts.values())==256 and n==counts["used"])
    completed=256-counts["unavailable"]-counts["malformed"]
    for d in rows:
        need(type(d["j"]) is int and 0<=d["j"]<n)
        need(3<=d["n"]<=20 and len(d["windows"])==3)
        for w in d["windows"]:
            need(len(w)==len(LABELS))
            need(all(type(k) is int and k in (0,1) and type(z) is int and 1<=z<=d["n"] for k,z in w))
    journal=Counter(d["j"] for d in rows)
    scores={}
    for i,k in enumerate(LABELS):
        correct=[sum(d["windows"][j][i][0] for d in rows) for j in range(3)]
        scores[k]=dict(correct=correct,marked=sum(correct[1:]),
                       ties=sum(w[i][1]>1 for d in rows for w in d["windows"][1:]))
    pairs={}
    for i,x in enumerate(LABELS):
        for j,y in enumerate(LABELS[:i]):
            diffs=[[w[j][0]-w[i][0] for w in d["windows"]] for d in rows]
            future=[b+c for _,b,c in diffs]
            pairs[y+"_"+x]=dict(better=sum(v>0 for v in future),worse=sum(v<0 for v in future),
                                  tied=future.count(0),net=sum(future),
                                  different=[sum(v[t]!=0 for v in diffs) for t in range(3)],
                                  both=sum(b!=0 and c!=0 for _,b,c in diffs),
                                  opposite=sum(b*c<0 for _,b,c in diffs))
            need(sum(future)==scores[y]["marked"]-scores[x]["marked"])
    a=pairs["caption_number"]
    checks=dict(completion=completed*100>=95*256,documents=n>=40,journals=len(journal)>=8,
                caption_wins=a["better"]>=8,number_wins=a["worse"]>=8,w2=a["different"][2]>=15)
    return dict(completed=completed,n=n,journals=len(journal),largest=max(journal.values(),default=0),
                scores=scores,pairs=pairs,checks=checks,advance=all(checks.values()))


def main(pin):
    raw=(ROOT/"screen.json").read_bytes()
    need(sha(raw)==pin)
    data=json.loads(raw)
    need(set(data["sources"])=={"PLAN.md","passages.py","screen.py","report.py"})
    for name,value in data["sources"].items():
        need(sha((ROOT/name).read_bytes())==value)
    out=report(data)
    print({k:v for k,v in out.items() if k!="pairs"})
    print(out["pairs"]["caption_number"])
    print(sha(pack(out)))


if __name__=="__main__":
    main(*sys.argv[1:])
