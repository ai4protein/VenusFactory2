"""Read only frozen decisions and evaluate over equally weighted terminal journals."""
from collections import Counter
from functools import lru_cache
import sys

import crossed
import method_order as m
from catalogue import need

saved=sys.path[:]
try:
    sys.path.insert(0,str(m.STUDY))
    import verify_rank
finally:
    sys.path[:]=saved

np=m.np
d=m.d
o=m.outcome_data
FULL=o.FULL
UNIT=m.contrasts.SCALE
ARMS=m.contrasts.GROUPS
EXTRA=("keep_best_alone","optimal_ties","tied_winner_chosen","keep_tied","offer_tied","previous_tied")
FIELDS=(*o.ELIGIBLE,*EXTRA)


class Held:
    """One to four questions per journal, balanced to the original 12-question units."""

    def __init__(self,rows,histories):
        need(2<=len(rows)<=171 and type(histories) is int and 2<=histories<=64)
        self.h=histories
        self.j=len(rows)
        self.n=self.h*self.j
        self.ns=[len(r["held"]) for r in rows]
        need(all(1<=v<=4 and 12%v==0 for v in self.ns))
        self.stop=np.cumsum(self.ns)
        self.start=np.concatenate(([0],self.stop[:-1]))
        flat=[v for r in rows for v in r["held"]]
        self.y=np.array([r[0] for r in flat],dtype=np.int64)
        self.x=np.array([r[1] for r in flat],dtype=np.int64)
        need(self.y.shape==(len(flat),) and self.x.shape==(len(flat),12,12))
        need(self.y.min()>=0 and self.y.max()<=11 and self.x.min()>=0 and self.x.max()<=10**6)
        self.y.flags.writeable=self.x.flags.writeable=False
        self.values=lru_cache(maxsize=512)(self.measure)

    def measure(self,poly):
        orders=d.ranking(poly,self.x)
        need(np.array_equal(orders,verify_rank.ordered(poly,self.x)))
        rank=orders[np.arange(len(self.y)),self.y]
        points=np.array(d.p.RECIPROCAL,dtype=np.int64)[rank]
        raw=np.add.reduceat(points,self.start)*(12//np.asarray(self.ns,dtype=np.int64))
        # Direct division by every attained rank and each journal size.
        for i,(left,end) in enumerate(zip(self.start,self.stop,strict=True)):
            expected=sum(27720//int(v) for v in rank[left:end])*12
            need(raw[i]*self.ns[i]==expected and 0<raw[i]<=FULL)
        result=np.tile(raw,self.h)
        result.flags.writeable=False
        return result


def direct_grade(menu,trace,fail):
    counts=Counter()
    for j in range(len(menu)):
        for k in range(menu.shape[1]):
            one=trace[j,k].tolist()
            act=one[8]
            valid={i:n for i,n in enumerate(menu[j,k].tolist()) if n>=0}
            m.independent_score.grade(counts,one[5:8],valid,act,fail)
            top={i for i,v in valid.items() if v==max(valid.values())}
            counts["keep_best_alone"]+=int(top=={0})
            if len(top)>1:
                counts["optimal_ties"]+=1
                counts["tied_winner_chosen"]+=act in top
                for i,label in enumerate(EXTRA[3:]):
                    counts[label]+=i in top
    return counts


def classified(menu,trace,failures):
    counts=o.diagnostics(menu,trace,failures)
    winners=menu==menu.max(axis=-1,keepdims=True)
    ties=winners.sum(axis=-1)>1
    counts["keep_best_alone"]=int((winners[...,0]&~ties).sum())
    counts["optimal_ties"]=int(ties.sum())
    counts["tied_winner_chosen"]=int((ties & o.selected(winners,trace[...,8])).sum())
    for i,name in enumerate(EXTRA[3:]):
        counts[name]=int((winners[...,i]&ties).sum())
    need(counts==direct_grade(menu,trace,failures))
    need(set(counts)==set(FIELDS))
    need(counts["decisions"]==sum(counts[k] for k in (
        "keep_best_alone","offer_best_alone","previous_best_alone","optimal_ties")))
    return counts


def actual(offers,block,held,trace,values,per_journal):
    """Only the installed-controller arm. Classify the choice against the whole target set."""
    stats={}
    data=[]
    h,j=held.h,held.j
    for arm in ARMS:
        chain=offers[block,arm]
        candidates=m.t.slow.programs(chain)
        v=np.column_stack([held.values(rule.rank) for rule in candidates])
        aggregate=v.reshape(h,j,6).sum(axis=1)
        records=trace[m.t.KEYS.index((arm,"native",5,"aligned"))]
        menu,acts,selected=o.values_and_actions(aggregate,records)
        all_menu=o.values_and_actions(v,np.repeat(records,j,axis=0))[0]
        for turn in range(1,6):
            k=turn-1
            def sum_of(g):
                return values[arm,"native",g].reshape(h,j).sum(axis=1)
            need(np.array_equal(5*menu[:,k,0],sum_of(k)))
            need(np.array_equal(5*selected[:,k],sum_of(turn)))
            ok=chain[k] is None
            stats[arm,turn,"decision"]=classified(menu[:,k:k+1],records[:,k:k+1],ok)
            repeated=np.repeat(records[:,k:k+1],j,axis=0)
            panel=classified(all_menu[:,k:k+1],repeated,ok)
            need(all(panel[key]==per_journal[arm,"native",turn][key] for key in o.ELIGIBLE))
            stats[arm,turn,"journal"]=panel
            for key in ("decisions","offers","predecessors","opportunities","invalid","duplicate",
                        "keep","install","restore"):
                need(stats[arm,turn,"decision"][key]*j==panel[key])
            for b in range(h):
                q=records[b,k].tolist()
                utility=menu[b,k].tolist()
                best=max(utility)
                form="failed" if ok else ("unchanged" if q[2]<0 else "valid")
                data.append((arm,b,turn,form,*q,*(u if u>=0 else "" for u in utility),
                             utility[q[8]]-utility[0],best-utility[q[8]],utility.count(best),j*FULL))
    return stats,data


def contrast(values):
    a=ARMS[0]
    for arm in ARMS[1:]:
        for key in ("draft","judge","judge_empty","native"):
            for gen in (0,1):
                need(np.array_equal(values[a,key,gen],values[arm,key,gen]))
    z=np.stack([sum(w*values[arm,key,g] for w,arm,key,g in c.terms) for c in m.contrasts.design()])
    need(z.dtype==np.int64 and z.shape[0]==crossed.WIDTH and np.max(np.abs(z))<=4*crossed.SCALE)
    return z


def evaluate(offers,block,ref,held,z,recount=False):
    m.verify(z,held.h)
    offsets=[]
    points={}
    for k in m.OFFSETS:
        expanded=np.repeat(z[k],held.j,axis=1)
        outcome=o.assigned(offers,block,ref,held,expanded)
        values,counts,_=outcome
        if recount:
            m.independent_score.verify(offers,block,ref,held,expanded,outcome)
        if k==0:
            stats,rows=actual(offers,block,held,z[k],values,counts)
        else:
            for key in values:
                if key[1] not in (*o.COMMON,"flat","flat_first"):
                    need(np.array_equal(values[key],offsets[0][key]))
        offsets.append(values)
        for key,vector in values.items():
            if key not in points:
                points[key]=vector.copy()
            else:
                points[key]+=vector
    need(all(v.min()>=0 and v.max()<=crossed.SCALE for v in points.values()))
    z=contrast(points).reshape(crossed.WIDTH,held.h,held.j)
    for key,x in points.items():
        need(np.array_equal(x,sum(v[key] for v in offsets)))
    return points,offsets,z,stats,rows
