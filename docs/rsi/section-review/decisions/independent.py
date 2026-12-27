"""Independent physical-method replay and additive decision diagnostics.
No imports from the decision engine and no file reads.
"""
from collections import Counter
from math import prod

LABELS=("g0","g1_linked","g1_rotated","g2_linked","g2_rotated","g3_linked","g3_rotated")
BASE={"never":("+00ooo","+00ooo"),"always":("+01ooo","+00ooo"),
      "latest":("+01uoo","+01uoo"),"proxy":("+01poo","+01poo"),
      "cumulative":("+01uoo","+01coo")}
ACTIONS=("install","reject","rollback","retain","forced_back","forced_keep")


def require(condition):
    if not condition:
        raise ValueError("Independent replay disagrees")


def sign(x):
    return (x>0)-(x<0)


def switch(expr,windows,t,current):
    require(t in (0,1) and current in (0,1))
    direction=1-2*current
    def physical(w):
        a,b=w
        return b[0]-a[0],a[2]-b[2],b[1]-a[1]
    du,dl,dd=physical(windows[t])
    old_u,old_l,_=physical(windows[0]) if t else (0,0,0)
    p=direction*sign(dl)
    f=dict(o=1,u=direction*du,p=p,d=direction*dd,
           e=p if abs(dl)>=200_000_000_000 else 0,
           t=int(du==0),b=int(du*dl<0),c=direction*(du+old_u),
           l=direction*sign(dl+old_l),v=direction*old_u,
           w=direction*sign(old_l),x=windows[t][current][0])
    terms=expr.split()
    require(1<=len(terms)<=12)
    require(all(len(z)==6 and z[0] in "+-" for z in terms))
    return sum(int(z[:3])*prod(f[k] for k in z[3:]) for z in terms)>0


def simulate(rows,rules):
    n=len(rows)
    totals=[[0]*3 for _ in range(3)]
    forced=0
    path=[]
    actions={a:dict(benefit=0,harm=0,tie=0,net=0,tied_prior=0,total=0) for a in ACTIONS}
    def record(action,before,after,selected):
        gap=after[selected][0]-after[1-selected][0]
        counts=actions[action]
        counts["total"]+=1
        counts["net"]+=gap
        counts["tied_prior"]+=int(before[0][0]==before[1][0])
        counts["benefit" if gap>0 else "harm" if gap<0 else "tie"]+=1
    for journal in rows:
        for k,windows in enumerate(journal):
            require(len(windows)==3 and all(len(w)==2 and all(len(m)==3 for m in w) for w in windows))
            w0,w1,w2=windows
            for i,(admit,undo) in enumerate(rules):
                for a in (0,1):
                    b=1-a
                    accepted=switch(admit,windows,0,a)
                    first=b if accepted else a
                    record("install" if accepted else "reject",w0,w1,first)
                    back=switch(undo,windows,1,b)
                    common=a if back else b
                    forced+=w2[common][0]
                    record("forced_back" if back else "forced_keep",w1,w2,common)
                    if accepted:
                        last=common
                        record("rollback" if back else "retain",w1,w2,last)
                    else:
                        last=a
                    path.append((accepted,back,w1[first][0],w2[last][0],w2[common][0]))
                    totals[i][k]+=w1[first][0]+w2[last][0]
    byline=list(map(sum,totals))
    bypair=list(map(sum,zip(*totals,strict=True)))
    raw=sum(byline)
    require(0<=raw==sum(bypair)<=72*n and 0<=forced<=36*n)
    for key,v in actions.items():
        m=actions["install"]["total"] if key in ("rollback","retain") else 18*n
        v["opportunities"]=m
        v["rate"]=v["total"]/m if m else None
    return dict(raw=raw,byline=byline,bypair=bypair,forced=forced,actions=actions,
                per100=100*raw/(72*n)),path


def difference(old,new):
    names=("new_install","new_reject","new_rollback","new_retain","forced_back","forced_keep")
    parts={k:Counter(dict(changes=0,gained=0,lost=0,same=0,net=0,carry=0)) for k in names}
    def add(k,delta,future=0):
        stats=parts[k]
        stats["changes"]+=1
        stats["gained" if delta>0 else "lost" if delta<0 else "same"]+=1
        stats["net"]+=delta
        stats["carry"]+=future
    for (a,b,x,y,z),(c,d,r,s,t) in zip(old,new,strict=True):
        if a!=c:
            add("new_install" if c else "new_reject",r-x,s-y)
        elif a and b!=d:
            require(x==r)
            add("new_rollback" if d else "new_retain",s-y)
        else:
            require((x,y)==(r,s))
        if b!=d:
            add("forced_back" if d else "forced_keep",t-z)
        else:
            require(t==z)
    total=sum(parts[k]["net"]+parts[k]["carry"] for k in names[:4])
    forced=sum(parts[k]["net"] for k in names[4:])
    return dict(real=total,forced=forced,detail=parts)


def reference(rows,trajectories,report):
    n=len(rows)
    require(n>0 and len(trajectories)==3 and report["journals"]==n)
    require(report["raw_denominator"]==72*n)
    require(all(set(line)==set(LABELS) for line in trajectories))
    require(all(len(journal)==3 for journal in rows))
    policies={g:[line[g] for line in trajectories] for g in LABELS}
    policies.update({name:[rule]*3 for name,rule in BASE.items()})
    tables=report["tables"]
    require(set(policies)==set(tables))
    paths={}
    for name,rules in policies.items():
        table,path=simulate(rows,rules)
        require(table==tables[name])
        paths[name]=path
    changes={}
    for i,j in [(0,1),(1,3),(3,5),(0,2),(2,4),(4,6),(0,5),(6,5)]:
        u,v=LABELS[i],LABELS[j]
        counts=difference(paths[u],paths[v])
        for k,key in (("real","raw"),("forced","forced")):
            require(counts[k]==tables[v][key]-tables[u][key])
        changes[v+"_minus_"+u]=counts
    return changes
