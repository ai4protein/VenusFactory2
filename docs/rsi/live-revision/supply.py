"""Post hoc trial supply above empirical Bayes. All forecasts use past windows."""
from collections import Counter
from fractions import Fraction as Q
import json

import lag_panel
import lag_rates
import lag_score
import audit_rates
from reader import digest, require, save, wire
from lag_transfer import avg, SCORED

LABELS = ("q","journal","weekday","recent","combined","jeffreys","half","double","day_prior")
POOLS = {"old":5,"enriched":9}
SCALE = 10**8


def enlarged(rate,venue,day):
    current = rate.predict(venue,day)
    n,k = rate._journals.get(venue,(0,0))
    strength = rate._strength
    size,hits = rate._weekdays.get(day,(0,0))
    q = rate._q
    weekday = (hits+q*8)/(size+8)

    def estimate(mu,factor):
        if not n or strength is None:
            return mu
        return (k+factor*strength*mu)/(n+factor*strength)
    extra = [Q(2*k+1,2*(n+1)) if n else q,estimate(q,Q(1,2)),estimate(q,2),estimate(weekday,1)]
    return current, (*current[:5],*[round(e*1_000_000) for e in extra]),n


def interval(days):
    return "negative" if days<0 else "same" if not days else "week" if days<=7 else (
        "to90" if days<=90 else "later")


def assess(panel,observed,raw):
    state = lag_rates.Rates()
    state.observe(tuple(observed[k][0] for k in panel[0]))
    history, portions = [],[]
    for i,group in enumerate(panel[1:]):
        rows = tuple(observed[k][0] for k in group)
        preds = [enlarged(state,j,d) for j,d,_ in rows]
        check = lag_score.aggregate(tuple((p[0],r[2]) for p,r in zip(preds,rows,strict=True)))
        require(check==raw["windows"][i],"forecast reconstruction")
        total = [0]*len(LABELS)
        for idx,((old,options,n),(venue,_,y)) in enumerate(zip(preds,rows,strict=True)):
            def loss(p):
                return (p-y*1_000_000)**2
            gap = [loss(old[-1])-loss(v) for v in options]
            total = [t+g for t,g in zip(total,gap,strict=True)]
            if i in SCORED:
                category = "none" if n==0 else "one" if n==1 else "2-4" if n<5 else "5+"
                portions.append((venue,category,interval(observed[group[idx]][1]),
                                 Q(-gap[0],SCALE*len(group)*len(SCORED))))
        history.append([Q(v,SCALE*len(rows)) for v in total])
        state.observe(rows)
    return history,portions


def trial(wave,n):
    offers = [r[:n] for r in wave]
    x,y,b,c = offers
    chosen = max(range(n),key=lambda j:x[j]+y[j])
    best = max([Q()]+[max(u,u+v)/2 for u,v in zip(b,c,strict=True)])
    if x[chosen]+y[chosen]<=0:
        return dict(action="R",candidate=None,gain="0",oracle=str(best))
    keep = x[chosen]+y[chosen]+b[chosen]>0
    value = (b[chosen]+keep*c[chosen])/2
    require(value<=best,"impossible gain")
    return dict(action="A" if keep else "W",candidate=LABELS[chosen],gain=str(value),oracle=str(best))


def summary(windows,n):
    cells = [[trial(rows[i:i+4],n) for i in (4,8,12,16)] for rows in windows]
    merged = [t for p in cells for t in p]
    waves = list(zip(*cells,strict=True))

    def signs(row):
        return dict(positive=sum(Q(t["gain"])>0 for t in row),
                    negative=sum(Q(t["gain"])<0 for t in row),
                    possible=sum(Q(t["oracle"])>0 for t in row))

    a,b = list(map(signs,cells)),list(map(signs,waves))
    feasible = (all(v["positive"]>0 and v["negative"]>0 for v in a+b)
                and all(v["possible"]>=3 for v in b))
    return dict(cells=cells,panels=a,waves=b,overall=signs(merged),feasible=feasible,
                gain=str(avg(Q(t["gain"]) for t in merged)),oracle=str(avg(Q(t["oracle"]) for t in merged)))


def attribute(portions):
    journals = Counter()
    data = {}
    for typ,ix in (("previous",1),("lag",2)):
        counts,totals = Counter(),Counter()
        for r in portions:
            counts[r[ix]] += 1
            totals[r[ix]] += r[3]
            if ix==1:
                journals[r[0]] += r[3]
        data[typ] = {k:dict(records=counts[k],gain=str(v)) for k,v in totals.items()}
    base = sum(journals.values())
    largest = max(sorted(journals),key=lambda k:abs(journals[k]))
    return dict(**data,total=str(base),journals=len(journals),
                largest=str(journals[largest]),without_largest=str(base-journals[largest]))


def evaluate(windows):
    require(len(windows)==4 and all(len(r)==20 and all(len(x)==9 for x in r) for r in windows),
            "calibration schedule")
    scores = {name:str(avg(r[i][j] for r in windows for i in SCORED)) for j,name in enumerate(LABELS)}
    return dict(unconditional=scores,comparisons={k:summary(windows,n) for k,n in POOLS.items()})


def run(data,groups,bank):
    require(len(groups)==4,"retrospective groups")
    observed = {r["number"]:lag_panel.outcome(r) for r in data}
    runs = [assess(g,observed,p) for g,p in zip(groups,bank["panels"],strict=True)]
    windows = [r[0] for r in runs]
    parts = [(j,a,b,x/len(groups)) for _,rr in runs for j,a,b,x in rr]
    analysis = attribute(parts)
    results = evaluate(windows)
    require(Q(analysis["total"])==-Q(results["unconditional"]["q"]),"contribution total")
    return dict(source=digest(wire(bank)),
                offers=[[[str(x) for x in w] for w in p] for p in windows],
                explanation=analysis,**results)


if __name__=="__main__":
    report,rows = lag_panel.source()
    panels,info = lag_panel.allocate(rows,report)
    bank = json.loads(lag_panel.PANEL.read_bytes())
    audit_rates.verify(rows,panels,bank,info=info)
    out = run(rows,panels,bank)
    save(lag_panel.BASE/"supply.json",out)
    print("gains", {k:round(float(Q(v)),4) for k,v in out["unconditional"].items()})
    for k,r in out["comparisons"].items():
        print(k,float(Q(r["gain"])),float(Q(r["oracle"])),r["overall"],r["feasible"])
    print(out["explanation"])
