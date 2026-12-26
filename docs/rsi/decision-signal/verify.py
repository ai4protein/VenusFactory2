"""Check exact decisions, sources, costs, leave-one ranges and later sensitivity.

Run directly. Standard library is enough unless --numpy is supplied.
"""
from pathlib import Path
import argparse
from hashlib import sha256
import json
import math

import independent
import orientation

HERE=Path(__file__).resolve().parent
MAP={"retain":"accept","H":"mean","gate":"fixed","development":"original",
     "refuse":"refuse","pooled":"pooled"}
for src,dst in [("historical","history"),("learned","learn"),("rotated","rotate")]:
    MAP.update({src+str(g):dst+str(g) for g in (2,3,4)})


def require(ok,why):
    if not ok:
        raise ValueError(why)


def close(a,b):
    if type(a) is dict:
        require(a.keys()==b.keys(),"fields")
        for k,v in a.items():
            close(v,b[k])
    elif type(a) is list:
        for u,v in zip(a,b,strict=True):
            close(u,v)
    elif type(a) is float:
        require(math.isclose(a,b,abs_tol=1e-12,rel_tol=1e-11),"numeric mismatch")
    else:
        require(a==b,"unequal values")


def compare(a,b):
    close(a["n"],b["offers"])
    close(a["failed"],b["failures"][5]*a["n"]//48)
    close(a["advantage"],b["advantages"])
    require(set(a["results"])==set(MAP.values()),"missing rules")
    for old,new in MAP.items():
        r=b["summary"][old]
        s=a["results"][new]
        close(s["actions"],b["actions"][old])
        close(s["regret"],r["regret"])
        close(s["matched"],r["matched"])
        close(s["withdrawal"],r["withdraw"])
        close(s["refusal"],r["refusal"])
        for i,letter in enumerate("RWA"):
            close(s["counts"][i],r["branches"][letter]["n"])
            close(s["terminal_errors"][i],r["branches"][letter]["terminal_error"])
        if old in b["full"]:
            d=a["paired"][new]
            close(d["mean"],b["full"][old])
            for group in ("path","set"):
                close(d["omit_"+group],b["omit"][group][old])
    verdict={MAP[k]:b["criterion"][k] for k in ("retain","H","pooled","rotated4")}
    verdict["growing"]=all(b["criterion"][k] for k in ("G2_to_G3","G3_to_G4"))
    verdict.update({k:b["full"][k]>0 for k in ("matched","refusal")})
    verdict["withdrawal"]=b["full"]["withdraw"]>0
    close(a["checks"],verdict)
    close(a["pass_all"],all(verdict.values()))


def verify(numpy=False):
    for name,pin in json.loads((HERE/"pins.json").read_bytes()).items():
        raw=(HERE/name).read_bytes().replace(b"\r\n",b"\n")
        require(sha256(raw).hexdigest()==pin,"changed file "+name)
    actual=json.loads((HERE/"result.json").read_bytes())
    exact=independent.main()
    flips=orientation.main()
    close(flips,json.loads((HERE/"orientation.json").read_bytes()))
    n=0
    for year in ("2020","2021"):
        compare(actual[year],exact[year])
        n+=sum(len(t) for t in exact[year]["actions"].values())
        for key,rec in flips[year].items():
            name=MAP[key if key in MAP else key+"4"]
            close(rec["natural"],actual[year]["results"][name]["regret"])
    require(n==18000,"incomplete action matrix")
    print("Verified",n,"actions, 30 regrets and the orientation diagnostic.")
    if numpy:
        import probe
        for y,z in ((2020,2021),(2021,2020)):
            close(actual[str(y)],probe.evaluate(probe.cohort(y),probe.cohort(z)))
        print("Floating point fits, signals and all comparison summaries reproduced.")
    print(json.dumps({y:{"paired":v["full"],"omissions":v["omit"]}
                      for y,v in exact.items()},sort_keys=True,indent=2))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--numpy",action="store_true")
    verify(parser.parse_args().numpy)
