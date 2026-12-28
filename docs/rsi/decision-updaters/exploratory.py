"""Exploratory, after the failed screen. No qualification or learning uses these results."""
from collections import Counter
from functools import lru_cache
import json
from math import fsum
import sys

from account_changes import shifts
from assess import SCALE
from panels import (ARMS, ACTIONS, HERE, Updater, evaluate, load, mean, need, pack,
                    paired, save, sha)


def describe(lines):
    records = [x for line in lines for j in line for x in j]
    n = len(records)
    counts = Counter(x[3] for x in records)
    costs = [SCALE*mean(x[i] for x in records) for i in range(5,9)]
    extra = costs[3]-fsum(costs[:3])
    need(extra>=-1e-8)
    return dict(loss=SCALE*mean(x[4] for x in records),selected=[counts[a] for a in ACTIONS],
                harmful=[sum(x[i]>0 for x in records) for i in (5,6,7)],
                parts=costs[:3]+[extra],regret=costs[-1],n=n)


def transitions(old,new):
    data = [shifts([j for line in old for j in line],
                   [j for line in new for j in line],k) for k in (0,1)]
    a,b = map(describe,(old,new))
    need(a["n"]==b["n"]==sum(x["pairs"] for x in data))
    need(abs(mean(d["gain"] for d in data)-(a["loss"]-b["loss"]))<1e-6)
    delta = [y-x for x,y in zip(a["parts"],b["parts"],strict=True)]
    need(abs(fsum(delta)-(b["loss"]-a["loss"]))<1e-6)
    return dict(parts=delta,loss=b["loss"]-a["loss"],signals=data)


def audit(panel,programs,report):
    (support,_),(target,_) = paired(panel)[3]
    final = report["rounds"][-1]
    need(final["wave"]==4 and len(target)==final["n"])
    @lru_cache(maxsize=None)
    def replay(rule):
        return evaluate(rule,support,target,True)
    result = {}
    for arm in ARMS:
        paths = [line for line in programs["lines"] if line["arm"]==arm]
        need(sorted(x["line"] for x in paths)==[0,1,2])
        def scores(g):
            return [replay(Updater(line["active"][g])) for line in paths]
        rows = [scores(g) for g in range(4)]
        stats = [describe(v) for v in rows]
        for s,t in zip(stats,final["tables"][arm],strict=True):
            need(abs(s["loss"]-t["loss"])<1e-6 and s["selected"]==t["taken"])
            for a,b in zip(s["parts"][:3]+[s["regret"]],t["errors"],strict=True):
                need(abs(a-b)<1e-6)
        decisions = [d for q in report["rounds"] for d in q["decisions"] if d["arm"]==arm]
        path_info = [dict(line=x["line"],decision=[d for d in final["decisions"]
                     if d["arm"]==arm and d["line"]==x["line"]][0],
                     losses=[describe([row[j]])["loss"] for row in rows]) for j,x in enumerate(paths)]
        for v in path_info:
            move = v["decision"]
            idx = {"keep":"incumbent","install":"offer","restore":"older"}[move["move"]]
            need(abs(move["alternatives"][idx][0]-v["losses"][3])<1e-6)
        result[arm] = dict(stats=stats,adjacent=[transitions(a,b) for a,b in zip(rows,rows[1:])],
                           final=path_info,prospective=Counter(t["move"] for t in decisions),
                           harmed=sum(t["harm"]>1e-10 for t in decisions),
                           restore_available=sum("older" in t["alternatives"] for t in decisions),
                           restore_best=sum("older" in d["alternatives"] and
                               d["alternatives"]["older"][0]+1e-10<min(d["alternatives"][k][0]
                                   for k in ("incumbent","offer")) for d in decisions))
    return result


if __name__=="__main__":
    need(len(sys.argv)==3 and sys.argv[1] in ("--write","--check"))
    def read(name):
        return json.loads((HERE/name).read_bytes())
    result = audit(load(sys.argv[2]),read("programs.json"),read("assessment.json"))
    path = HERE/"exploratory.json"
    if sys.argv[1]=="--write":
        save(path,result)
    need(pack(result)==path.read_bytes())
    print(sha(pack(result)))
