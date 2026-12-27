"""Portable offline score verification. No receipt or model API is required."""
from pathlib import Path
from hashlib import sha256
from random import Random
import json
import selector as s
from selector import need,wire,digest
from scoring import calculate
from alternative import run

NAMES=("g0","g1_linked","g1_rotated","g2_rotated","g2_linked","g3_linked","g3_rotated")


def decode(codes):
    need(len(codes)==12)
    terms=[]
    for c in codes:
        need(len(c)==4 and all(type(q) is int for q in c))
        need(abs(c[0])<=99 and all(0<=k<len(s.VOCAB) for k in c[1:]))
        terms.append(f"{c[0]:+03d}"+"".join(s.VOCAB[v] for v in c[1:]))
    return s.parse(" ".join(terms))


def verify():
    data=s.source()
    for name,checksum in (
        ("coefficients.json","0aed4338bd630a52ec281e5d4abef264c8a157eb720ea12bdd433c921e0816cd"),
        ("resource_counts.json","c4925a5e22676fe472c9024aaf26151cffef3e04d384ee9f9f2b64631ad476f0"),
        ("scores.json","2b58a04cea962e79af0c6d86ccfc6d7ed67bda1a40c47d0acbbadedd5b124739"),
    ):
        need(digest(Path(name).read_bytes())==checksum)
    need(sha256(data).hexdigest()==s.SOURCE)
    need(digest(Path("PLAN.md").read_bytes())==s.PLAN)
    panels=json.loads(data)["values"]
    need(len(panels)==115)
    Random(27831).shuffle(panels)
    raw=json.loads(Path("coefficients.json").read_bytes())
    need(set(raw)==set(NAMES))
    rules={k:decode(raw[k]) for k in NAMES}
    test=[[tuple(w["by_method"][1:3]) for w in group] for group in panels[-35:]]
    observed=calculate(rules,test)
    need(wire(observed)==Path("scores.json").read_bytes())
    for k,rule in dict(rules,direct="+01uoo",proxy="+01poo").items():
        score=observed["results"][k]
        for forced,field in ((True,"common"),(False,"actions")):
            counters,_=run(panels[-35:],rule,forced)
            for part,metrics in score[field].items():
                for name,val in metrics.items():
                    if name=="conditional_accuracy":
                        n=counters[part,"n"]
                        need(val==(counters[part,"points"]/(2*n) if n else None))
                    else:
                        need(counters[part,name]==val)
        print(k,score["answers"],"/",score["papers"])
    print("Verified",len(observed["contrasts"]),"contrasts",digest(wire(observed)))


if __name__=="__main__":
    verify()
