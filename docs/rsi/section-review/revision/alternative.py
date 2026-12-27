from collections import Counter


def signed(q):
    return 0 if not q else (1 if q>0 else -1)


def value(col):
    return sum(col[:2])


def run(panels,weights,force):
    stats=Counter()
    all_answers=[]
    for idx,group in enumerate(panels):
        # Use physical column 1 as the positive direction.
        left=[v["by_method"][1] for v in group]
        right=[v["by_method"][2] for v in group]
        score=[value(a)-value(b) for a,b in zip(left,right)]
        brier=[round(10**12*b[3])-round(10**12*a[3]) for a,b in zip(left,right)]
        for start in (-1,1):
            current=-start if force else start
            for t in ((2,) if force else (1,2,3)):
                direction=-current
                f={"o":1,"u":score[t-1]*direction,"p":signed(brier[t-1])*direction,
                   "c":sum(score[:t])*direction,"l":signed(sum(brier[:t]))*direction,
                   "e":signed(brier[t-1])*direction if abs(brier[t-1])>=200000000000 else 0,
                   "t":int(score[t-1]==0),"b":int(score[t-1]*brier[t-1]<0),
                   "r":int(start!=current),"s":t,
                   "d":(left[t-1][2]-right[t-1][2])*direction}
                switch=sum(int(term[:3])*f[term[3]]*f[term[4]]*f[term[5]] for term in weights.split())>0
                action=(("install" if switch else "reject") if current==start else
                        ("rollback" if switch else "retain"))
                if switch:
                    current=-current
                credit=value(left[t] if current>0 else right[t])
                gap=score[t]*current
                all_answers.append((idx,start,t,current,credit,action))
                for category in ("all",action,"prior_tied" if f["t"] else "prior_not_tied"):
                    stats[category,"n"]+=1
                    stats[category,"points"]+=credit
                    stats[category,"net"]+=gap
                    stats[category,"benefit" if gap>0 else "harm" if gap<0 else "tie"]+=1
    return stats,all_answers
