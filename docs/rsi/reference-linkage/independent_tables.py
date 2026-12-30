"""A second specification of every signed contrast and of retrospective opportunity counts."""
from collections import Counter
from fractions import Fraction as F

from independent_paths import ARMS, METHODS, ONE, TOPICS, require

SCALE=30*ONE


def contrasts(v,k):
    """Evaluate a single paired cell by direct subtraction on integer units."""
    a,b,c=ARMS
    def x(name,g=5,arm=a):
        return v[arm,name,g][k]

    def change(name,arm=a):
        return x(name,5,arm)-x(name,1,arm)

    def learn(g,arm=a):
        return x("judge",g,arm)-x("judge_empty",g,arm)

    def delta(arm):
        return learn(5,arm)-learn(1,arm)

    out=dict(judgment_change=change("judge"),benefit_change=delta(a),delayed_value=learn(5),
             delayed_alignment=x("judge")-x("judge_shift"))
    for other in (b,c):
        out["benefit_vs_"+other]=delta(a)-delta(other)
        out["judgment_vs_"+other]=change("judge")-change("judge",other)
    for g in range(2,6):
        out["benefit_step_"+str(g)]=learn(g)-learn(g-1)
    out["active_change"]=x("native")-x("native",0)
    for mode in ("accept","prior","audit","start","no_return","shift","empty"):
        out["active_vs_"+mode]=x("native")-x("native_"+mode)
    for arm in (b,c):
        out["active_vs_"+arm]=x("native")-x("native",5,arm)
    for mode in ("prior","audit"):
        out["judge_vs_"+mode]=x("judge")-x("judge_"+mode)
    out["fewer_flat_audits"]=x("flat_first")-x("flat")
    for name in ("judge","native"):
        for mode in ("first","fixed"):
            out[name+"_vs_"+mode]=x(name)-x(name+"_"+mode)
    for method in METHODS[1:]:
        out["active_vs_"+method]=x("native")-x(method)
    require(len(out)==34)
    return out


def positioning(v,records,g,b,k,h,j):
    for arm in ARMS:
        for t in range(6):
            columns=records[g,b,k,arm,t]
            require(columns["denominator"]==h*j*5*ONE)
            vals={label:sum(numbers) for (a,label,index),numbers in v.items() if a==arm and index==t}
            vals["benefit"]=vals["judge"]-vals["judge_empty"]
            require(columns==dict(denominator=h*j*5*ONE,**vals))


def reduce(values,observed,g,block,h,j):
    summed={}
    for offset,v in enumerate(values):
        for k,row in v.items():
            if k not in summed:
                summed[k]=list(row)
            else:
                summed[k]=[x+y for x,y in zip(summed[k],row,strict=True)]
    require(offset==5)
    for i in range(h):
        for l in range(j):
            out=contrasts(summed,i*j+l)
            require(list(out)==observed["keys"])
            for key,x in out.items():
                require(observed["values"][g][observed["keys"].index(key)][block][i][l]==x)
    return h*j*34


def count(row,trace,utilities,missing):
    a=trace[8]
    menu={k:v for k,v in enumerate(utilities) if v is not None}
    correct={i for i in menu if menu[i]==max(menu.values())}
    first={i for i in menu if trace[i+5]==min(trace[v+5] for v in menu)}
    chosen=("keep","install","restore")[a]
    flat=len(menu)>1 and first==menu.keys()
    gain=menu[a]-menu[0]
    many=len(correct)>1
    row["decisions"]+=1
    row["offers"]+=1 in menu
    row["predecessors"]+=2 in menu
    row["opportunities"]+=len(menu)>1
    row[chosen]+=1
    row["terminal_varies"]+=correct!=menu.keys()
    row["immediate_flat"]+=flat
    row["harm_total"]+=max(0,-gain)
    row["gain_total"]+=max(0,gain)
    row["loss_total"]+=max(menu.values())-menu[a]
    if 1 not in menu:
        row["invalid" if missing else "duplicate"]+=1
    if many:
        row["optimal_ties"]+=1
        row["tied_winner_chosen"]+=a in correct
        for i in correct:
            row[("keep_tied","offer_tied","previous_tied")[i]]+=1
    else:
        z=next(iter(correct))
        name=("keep","offer","previous")[z]
        row[name+"_best_alone"]+=1
        if z!=0 and a!=z:
            row["best_"+name+"_missed"]+=1
    if gain!=0:
        row[chosen+("_harmed" if gain<0 else "_helped")]+=1
    if a not in correct:
        row["below"]+=1
        row[chosen+("_suboptimal" if a else "_missed")]+=1
        if flat:
            row["flat_errors"]+=1
        elif first.isdisjoint(correct):
            row["disjoint_errors"]+=1
        else:
            row["tie_errors" if a in first else "departures"]+=1


def means(z,selected=None):
    total=0
    n=0
    for block in z:
        for row in block:
            for j,v in enumerate(row):
                if selected is None or selected[j]==0:
                    total+=v
                    n+=1
    return F(total,SCALE*n)


def omit(z):
    n=len(z)*len(z[0])*len(z[0][0])
    total=sum(sum(row) for block in z for row in block)
    axis=([sum(map(sum,b)) for b in z],
          [sum(sum(b[k]) for b in z) for k in range(len(z[0]))],
          [sum(row[k] for block in z for row in block) for k in range(len(z[0][0]))])
    return [[F(total-v,SCALE*(n-n//len(d))) for v in d] for d in axis]


def check_points(cells,stats,mask,sensitivity):
    require(cells["units"]==SCALE and len(cells["keys"])==len(stats["contrasts"])==34)
    require(stats["strata"]==list(TOPICS) and stats["omissions"]==["writers","support","journals"])
    group_names=["learning"]*12+["authority"]*12+["acquisition"]*5+["retrieval"]*5
    passing={q:True for q in group_names}
    signs=Counter()
    for idx,n in enumerate(cells["keys"]):
        row=stats["contrasts"][idx]
        require((n,group_names[idx])==(row["contrast"],row["family"]))
        x,y=[cells["values"][g][idx] for g in TOPICS]
        u,v=means(x),means(y)
        point=(u+v)/2
        require(F(*row["estimate"])==point and list(map(lambda a:F(*a),row["strata"]))==[u,v])
        z=[means(cells["values"][g][idx],mask[g]["journal"]) for g in TOPICS]
        for g,a,b in zip((*TOPICS,"pooled"),(u,v,point),(*z,sum(z)/2),strict=True):
            r=sensitivity[n,g]
            diff=(a>0)-(a<0)!=(b>0)-(b<0)
            require(r==(a,b,b-a,int(diff)))
            signs[g]+=diff
        a,b=omit(x),omit(y)
        minima=[min((l+r)/2 for l,r in zip(a[0],b[0],strict=True))]
        for j in (1,2):
            minima.append(min((min(a[j])+v)/2,(min(b[j])+u)/2))
        require(minima==[F(*t) for t in row["minimum_after_omission"]])
        threshold=5 if n in ("judgment_change","benefit_change","active_change") else 0
        require(row["minimum"]==threshold)
        bounds=row["interval_units"]
        require(set(bounds)=={"writers","journals","support","writers_journals","all"})
        passes=(min(u,v,*minima)>0 and point>=F(threshold,1000) and
                all(low>0 for low,left,right in bounds.values()))
        require(row["passes"]==passes)
        passing[group_names[idx]]&=passes
    require(passing==stats["all_in_family"])
    return signs
