"""Common upgrade challenges with the same incoming proposals for every judge."""
from collections import Counter, defaultdict
from itertools import permutations
from scripts.evidence_lab import run_lineage as run, check_lineage as independent
from scripts.evidence_lab.lineage_rank import CHANGES, PATHS, minus
from scripts.evidence_lab.lineage_statistics import SUPERVISOR, RANK

BASE=run.policy.BASE_GATE
PRIMARY=(0,1,2)
OFFERS=176


def trials(data):
    """All rankings are in 1/RANK points. No duplicates are removed."""
    bank={}
    for p in PATHS:
        for arm in run.ARMS:
            for g in range(2,6):
                v=data["offered"][arm][p][g-1]
                u=data["credit"][arm][p][g-2]
                bank[f"{p}-{arm}-{g}"]=minus(v,u)
    run.check(len(bank)==192,"Offer count")
    return bank


def fees(a,b,c):
    y,z=sum(b),sum(c)
    best=max(0,y,y+z)
    return {"R":best, "W":best-y, "A":best-y-z}


def scenarios(bank,groups,order):
    """Pair groups within period, then permute periods, holding group membership fixed."""
    for j in range(groups//6):
        packet={}
        for key,d in bank.items():
            a,b,c=(d[j*6+2*k:j*6+2*k+2] for k in order)
            run.check(len(a)==len(b)==len(c)==2,"Bad period")
            packet[key]=(a,b,c,fees(a,b,c))
        yield packet


def support(bank,groups,order):
    counts=defaultdict(list)
    for j,packet in enumerate(scenarios(bank,groups,order)):
        for k,(a,b,c,cost) in packet.items():
            action=run.policy.gate(BASE,a,b)
            alternative="A" if (action=="W" or (action=="R" and sum(a)+sum(b)>0)) else "W"
            benefit=cost[action]-cost[alternative]
            counts[action,(benefit>0)-(benefit<0)].append((j,k.split("-")[0]))
    table={}
    enough=True
    for a in ("R","A","W"):
        table[a]={}
        for sign in (-1,0,1):
            values=counts[a,sign]
            n=len(values)
            sets=len({j for j,_ in values})
            paths=len({p for _,p in values})
            table[a][str(sign)]=dict(n=n,sets=sets,paths=paths)
            if sign and (sets<4 or paths<8):
                enough=False
    return dict(eligible=enough,branches=table)


def judges(histories,p):
    out={f"g{g}":histories[p+"-adaptive"][g-1]["retained"]["gate"] for g in run.GENERATIONS}
    out.update({arm:histories[p+"-"+arm][-1]["retained"]["gate"] for arm in ("mixed","blind")})
    return dict(out,fixed=BASE)


def assess(data,ledger,order=PRIMARY):
    bank=trials(data)
    groups=data["groups"]
    paths={p:judges(ledger["histories"],p) for p in PATHS}
    regret={k:{p:[] for p in PATHS} for k in [*paths["1"],"accept","reject","continue"]}
    actions={k:Counter() for k in regret}
    strings={p:[] for p in PATHS}
    checks=0
    switched={k:{a:set() for a in ("R","A","W")} for k in paths["1"]}
    paired={base:{a:{b:Counter() for b in "RAW"} for a in "RAW"} for base in ("g1","fixed")}
    for packet in scenarios(bank,groups,order):
        for p,gates in paths.items():
            cases=[k for k in bank if not k.startswith(p+"-")]
            run.check(len(cases)==OFFERS,"Own proposals not excluded")
            sums=Counter()
            raw=[]
            for k in cases:
                a,b,c,cost=packet[k]
                selected={key:run.policy.gate(spec,a,b) for key,spec in gates.items()}
                if order==PRIMARY:
                    for key,spec in gates.items():
                        run.check(selected[key]==independent.gate(spec,a,b),"Supervisor mismatch")
                        checks+=1
                last=selected["g5"]
                selected.update(accept="A",reject="R",**{"continue":"R" if last=="R" else "A"})
                if order==PRIMARY:
                    raw.append(last)
                    for key in gates:
                        if selected[key]!=selected["fixed"]:
                            switched[key][selected["fixed"]].add(p)
                    for base, cells in paired.items():
                        old=selected[base]
                        delta=cost[old]-cost[last]
                        row=cells[old][last]
                        row["n"]+=1
                        row["better"]+=delta>0
                        row["worse"]+=delta<0
                        row["tied"]+=delta==0
                        row["net"]+=delta
                        row["terminal_corrected"]+=int(
                            sum(c)<0 if old=="A" else sum(c)>0)-int(
                            sum(c)<0 if last=="A" else sum(c)>0)
                        row["c_positive"]+=sum(c)>0
                        row["c_negative"]+=sum(c)<0
                for key,action in selected.items():
                    sums[key]+=cost[action]
                    stats=actions[key]
                    stats[action]+=1
                    stats["terminal_error"]+=int(sum(c)<0 if action=="A" else sum(c)>0)
                    stats["positive_regret"]+=cost[action]>0
                    stats["changed_"+selected["fixed"]]+=action!=selected["fixed"]
                    if action=="W":
                        stats["helped"]+=sum(c)<0
                        stats["tied"]+=sum(c)==0
                        stats["harmed"]+=sum(c)>0
            for key in regret:
                regret[key][p].append(sums[key])
            if order==PRIMARY:
                strings[p].append("".join(raw))
    run.check(SUPERVISOR==RANK*4*OFFERS,"Scale")
    changes={}
    if order==PRIMARY:
        for key,branches in switched.items():
            changes[key]={a:dict(paths=sorted(ids,key=int),
                                 rules=len({tuple(paths[p][key]) for p in ids}))
                          for a,ids in branches.items()}
        for base,cells in paired.items():
            measured=sum(row["net"] for branch in cells.values() for row in branch.values())
            predicted=sum(map(sum,regret[base].values()))-sum(map(sum,regret["g5"].values()))
            run.check(measured==predicted,"Action attribution")
    return dict(unit=SUPERVISOR,sets=groups//6,unused=groups%6,regret=regret,
                changed_judges=changes,paired=paired if order==PRIMARY else {},
                actions={k:dict(a) for k,a in actions.items()},choices=strings,
                support=support(bank,groups,order),verified=checks)


def contrasts(data):
    results={}
    values=data["regret"]
    for p in PATHS:
        for a,b in CHANGES:
            results.setdefault(f"supervisor_{a}_{b}",[]).append(
                minus(values[f"g{a}"][p], values[f"g{b}"][p]))
        for k in ("fixed","accept","reject","blind","mixed","continue"):
            results.setdefault(f"supervisor_{k}",[]).append(minus(values[k][p],values["g5"][p]))
    run.check(len(results)==11,"Supervisor contrast inventory")
    return results


def order_check(data,ledger,primary):
    output={}
    for order in permutations(PRIMARY):
        d = primary if order==PRIMARY else assess(data,ledger,order)
        savings={k:sum(map(sum,m))/(12*d["sets"]*SUPERVISOR) for k,m in contrasts(d).items()}
        output["".join(str(i+1) for i in order)] = dict(
            savings=savings,support=d["support"],actions=d["actions"]["g5"])
    return output
