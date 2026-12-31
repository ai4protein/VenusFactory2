"""Exact crossing, step estimates, sensitivity, actual decisions and paired observations."""
from collections import Counter, defaultdict
from fractions import Fraction as F

import crossed as stats
import journal_scores as s
from catalogue import need, pack

np=s.np
GROUPS=stats.GROUPS
ARMS=s.ARMS
MEASURES=("draft","judge","benefit","native")
LEVELS=("balanced",*s.m.OFFSETS)
COLUMNS=(*s.o.COLUMNS,"benefit")
COUNTS=("decision","journal")
BLOCKS=range(12)
STEPS=range(6)
POSITIONS=("topic","block","offset","arm","generation","denominator",*COLUMNS)
TACTICS=("topic","block","arm","history","generation","offer_status",*s.m.t.slow.Step._fields,
         "keep_score","offer_score","previous_score","change","loss","best_count","denominator")
ERRORS=("topic","block","arm","generation","unit","utility_denominator",*s.FIELDS)
STEP=("topic","offset","arm","measure","generation","value_num","value_den","delta_num","delta_den")
SENSITIVITY=("contrast","scope","full_num","full_den","restricted_num","restricted_den",
             "change_num","change_den","sign_change")


def rational(x):
    need(isinstance(x,F))
    return (x.numerator,x.denominator)


def sign(x):
    return int(x>0)-int(x<0)


def means(rows,nums,den,block,offset,topic):
    for a in ARMS:
        for k in STEPS:
            v={name:int(nums[a,name,k].sum()) for name in s.o.COLUMNS}
            v["benefit"]=v["judge"]-v["judge_empty"]
            need(min(v[n] for n in s.o.COLUMNS)>=0 and max(v.values())<=den)
            rows.append((topic,block,offset,a,k,den,*(v[name] for name in COLUMNS)))


def steps(position):
    sums=defaultdict(F)
    observed=set()
    for row in position:
        topic,b,offset,arm,g,den,*raw=row
        key=tuple(row[:5])
        need(topic in GROUPS and offset in s.m.OFFSETS and b in BLOCKS and g in STEPS and arm in ARMS)
        need(den>0 and key not in observed)
        observed.add(key)
        values=dict(zip(COLUMNS,raw,strict=True))
        for name in MEASURES:
            sums[topic,offset,arm,name,g]+=F(values[name],den*len(BLOCKS))
    need(len(observed)==len(GROUPS)*len(BLOCKS)*len(s.m.OFFSETS)*len(ARMS)*len(STEPS))
    output=[]
    for group in (*GROUPS,"pooled"):
        for offset in LEVELS:
            for a in ARMS:
                for field in MEASURES:
                    before=None
                    for g in STEPS:
                        topics=GROUPS if group=="pooled" else (group,)
                        offsets=s.m.OFFSETS if offset=="balanced" else (offset,)
                        y=sum(sums[t,k,a,field,g] for t in topics for k in offsets)/(len(topics)*len(offsets))
                        delta=("","") if before is None else rational(y-before)
                        output.append((group,offset,a,field,g,*rational(y),*delta))
                        before=y
    return output


def values_for(steps_table):
    return {tuple(row[:5]):F(*row[5:7]) for row in steps_table}


def check_steps(steps_table,summary):
    v=values_for(steps_table)
    need(len(v)==len(steps_table))
    a,b,c=ARMS
    for group in (*GROUPS,"pooled"):
        for level in LEVELS:
            for name in MEASURES:
                for g in (0,1):
                    need(len({v[group,level,arm,name,g] for arm in ARMS})==1)
                for arm in ARMS:
                    for g in STEPS:
                        if name in ("draft","native"):
                            need(v[group,level,arm,name,g]==v[group,0,arm,name,g])
        def by(name,g,arm=a):
            return v[group,"balanced",arm,name,g]
        def delta(name,arm=a):
            return by(name,5,arm)-by(name,1,arm)
        expected={"judgment_change":delta("judge"),"benefit_change":delta("benefit"),
                  "delayed_value":by("benefit",5),"active_change":by("native",5)-by("native",0)}
        for other in (b,c):
            expected["judgment_vs_"+other]=delta("judge")-delta("judge",other)
            expected["benefit_vs_"+other]=delta("benefit")-delta("benefit",other)
            expected["active_vs_"+other]=by("native",5)-by("native",5,other)
        for g in range(2,6):
            expected["benefit_step_"+str(g)]=by("benefit",g)-by("benefit",g-1)
        measured={r["contrast"]:F(*(r["estimate"] if group=="pooled" else r["strata"][GROUPS.index(group)]))
                  for r in summary["contrasts"]}
        need(all(measured[k]==x for k,x in expected.items()))


def sensitivity(arrays,flags):
    report=[]
    for k,c in enumerate(s.m.contrasts.design()):
        paired={}
        restricted={}
        for g in GROUPS:
            x=arrays[g][k]
            mask=flags[g]["journal"]
            need(len(mask)==x.shape[-1] and all(type(v) is int and v in (0,1) for v in mask))
            need(mask.count(0)>1)
            z=x[:,:,np.asarray(mask)==0]
            paired[g]=F(int(x.sum()),x.size*stats.SCALE)
            restricted[g]=F(int(z.sum()),z.size*stats.SCALE)
        for d in (paired,restricted):
            d["pooled"]=sum(d.values())/2
        for g in (*GROUPS,"pooled"):
            u,v=paired[g],restricted[g]
            report.append((c.name,g,*rational(u),*rational(v),*rational(v-u),int(sign(u)!=sign(v))))
    return report


def error_rows(raw,topic,b,j):
    for arm in ARMS:
        for step in range(1,6):
            for mode in COUNTS:
                z=raw[arm,step,mode]
                need(set(z)==set(s.FIELDS))
                unit=s.FULL*(j if mode=="decision" else 1)
                yield (topic,b,arm,step,mode,unit,*(z[key] for key in s.FIELDS))


def check_decisions(actions,totals,sizes):
    observed={}
    for row in actions:
        x=dict(zip(TACTICS,row,strict=True))
        topic,b,a,h,g=row[:5]
        count,n=sizes[topic]
        need(0<=h<count and b in BLOCKS and a in ARMS and g in range(1,6))
        need(x["denominator"]==n*s.FULL)
        valid={i:x[name] for i,name in enumerate(("keep_score","offer_score","previous_score")) if x[name]!=""}
        need(0 in valid and x["action"] in valid and all(0<v<=x["denominator"] for v in valid.values()))
        need(set(valid)=={i for i,key in enumerate(("keep","install","restore")) if x[key]>=0})
        need((1 in valid)==(x["offer_status"]=="valid"))
        taken=valid[x["action"]]
        need(x["change"]==taken-valid[0] and x["loss"]==max(valid.values())-taken)
        need(x["best_count"]==sum(v==max(valid.values()) for v in valid.values()))
        key=(topic,b,a,h,g)
        need(key not in observed)
        observed[key]=x
        if g>1:
            prior=observed[topic,b,a,h,g-1]
            need(x["keep_score"]==prior["keep_score"]+prior["change"])
    need(len(observed)==sum(v[0] for v in sizes.values())*12*3*5)
    count=Counter()
    for row in totals:
        topic,b,a,g,mode,unit,*values=row
        h,j=sizes[topic]
        q=dict(zip(s.FIELDS,values,strict=True))
        count[topic,b,a,g,mode]+=1
        need(q["decisions"]==(h if mode=="decision" else h*j))
        if mode=="decision":
            rec=[observed[topic,b,a,i,g] for i in range(h)]
            need(q["loss_total"]==sum(v["loss"] for v in rec))
            need(q["optimal_ties"]==sum(v["best_count"]>1 for v in rec))
            need(q["invalid"]==sum(v["offer_status"]=="failed" for v in rec))
            need(q["duplicate"]==sum(v["offer_status"]=="unchanged" for v in rec))
            need(q["below"]==sum(v["loss"]>0 for v in rec))
            need(q["harm_total"]==sum(max(0,-v["change"]) for v in rec))
            need(q["gain_total"]==sum(max(0,v["change"]) for v in rec))
    need(len(count)==len(GROUPS)*12*3*5*2 and set(count.values())=={1})


def summarize(arrays,positions,decisions,errors,flags):
    stats.dimensions(arrays)
    sizes={g:z.shape[2:] for g,z in arrays.items()}
    check_decisions(decisions,errors,sizes)
    trajectory=steps(positions)
    point=stats.summarize(arrays)
    check_steps(trajectory,point)
    seen=sensitivity(arrays,flags)
    paired=dict(units=stats.SCALE,keys=[r["contrast"] for r in point["contrasts"]],
                axes=["contrast","writer_block","support_history","evaluation_journal"],
                values={g:arrays[g].tolist() for g in GROUPS})
    out={"paired.json":pack(paired),"estimates.json":pack(point)}
    for name,header,rows in (("by_position",POSITIONS,positions),("controller",TACTICS,decisions),
                             ("errors",ERRORS,errors),("steps",STEP,trajectory),("sensitivity",SENSITIVITY,seen)):
        need(len(header)==len(set(header)))
        out[name+".csv"]=s.o.csv_file(header,rows)
    return out
