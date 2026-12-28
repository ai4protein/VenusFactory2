"""Summarize paired paths. Fractions decide all strict inequalities."""
from collections import Counter, defaultdict
from fractions import Fraction as Q
from functools import lru_cache
from operator import itemgetter
from random import Random

import check_screen
from experiment import BLOCKS, LIVE, need

NAMES = ("hold","accept","rollback")
ZERO = Q()
SCALE = 10**12


def val(score):
    first, second, last = map(Q,score[:3])
    return (first+second+last)/3, last


def delta(a,b):
    return a[0]-b[0], a[1]-b[1]


def average(rows):
    return tuple(sum(items,ZERO)/len(items) for items in zip(*rows,strict=True))


def actual(rec):
    return val(rec["audit"][rec["choice"]])


class Paired:
    def __init__(self):
        self.by_key = defaultdict(list)

    def add(self, name, b, line, vector):
        self.by_key[name].append((b, line, *vector))

    def means(self, name):
        return average([v[2:] for v in self.by_key[name]])

    def intervals(self):
        rng = Random(471041)
        boot = [itemgetter(*(rng.randrange(BLOCKS) for _ in range(BLOCKS))) for _ in range(20000)]

        @lru_cache(maxsize=None)
        def bounds(ticks):
            if max(ticks)==min(ticks):
                return [ticks[0]/SCALE]*2
            values = sorted(sum(draw(ticks)) for draw in boot)
            return [values[k]/(BLOCKS*SCALE) for k in (500,19499)]

        def summary(entries, j):
            blocks = [sum((x[j] for x in entries if x[0]==b),ZERO) for b in range(BLOCKS)]
            lines = [sum((x[j] for x in entries if x[1]==i),ZERO) for i in range(3)]
            counts = Counter(x[:2] for x in entries)
            need(len(counts)==BLOCKS*3 and len(set(counts.values()))==1)
            n = len(entries)
            ticks = tuple(round(SCALE*x*BLOCKS/n) for x in blocks)
            return dict(mean=float(sum(blocks,ZERO)/n), interval=bounds(ticks),
                        blocks=[float(x*BLOCKS/n) for x in blocks],
                        lines=[float(x*3/n) for x in lines],
                        positive=sum(x>0 for x in blocks), negative=sum(x<0 for x in blocks))
        return {key:dict(value=summary(rows,2), terminal=summary(rows,3))
                for key, rows in self.by_key.items()}


class Counts:
    def __init__(self):
        self.rows = Counter()
        self.blocks = defaultdict(set)

    def add(self,b,**fields):
        for k, v in fields.items():
            self.rows[k] += int(v)
            if v:
                self.blocks[k].add(b)

    def report(self):
        return {k:dict(rows=v,blocks=len(self.blocks[k])) for k,v in self.rows.items()}


def by_assignment(index, pairs, donors):
    counts = {k:Counts() for k in NAMES}
    for (b, line, g, name, arm, prior, shift), both in index.items():
        if name != "fork" or arm != "both" or shift:
            continue
        def pick(a, s=0):
            return index[b,line,g,"fork",a,prior,s]
        base, gen, app = map(pick, ("neither","generate","approve"))
        need(app["options"]==base["options"] and gen["options"]==both["options"])
        before = index[b,line,g-1,"spine","assigned",-1,0]
        values = [val(x)[0] for x in before["audit"]]
        signed = values[prior]-(values[0] if prior else max(values[1:]))
        error = signed<0
        label = NAMES[prior]
        changed = both["choice"]!=base["choice"]
        installed = both["after"][-1]!=base["after"][-1]
        counts[label].add(
            b, assigned=True, harm=error, benefit=signed>0, tie=signed==0,
            next_action=error and changed, next_program=error and installed,
            candidate=both["candidate"]!=base["candidate"],
            novel=both["candidate"] not in donors,
            graft=both["fallback"]>0,
            generator_action=gen["choice"]!=base["choice"],
            gate_action=app["choice"]!=base["choice"],
            gate_with_repair=both["choice"]!=gen["choice"],
            better=actual(both)[0]>actual(base)[0], worse=actual(both)[0]<actual(base)[0])
        if not error:
            need(base["after"] == both["after"] and base["candidate"] == both["candidate"])
        placebo = [actual(pick("both", j)) for j in range(1,BLOCKS)]
        joint = delta(actual(both),actual(base))
        generator = delta(actual(gen),actual(base))
        gate = delta(actual(app),actual(base))
        terms = dict(both=joint, generate=generator, approve=gate,
                     interaction=delta(delta(joint,generator),gate),
                     rotated=delta(actual(both),placebo[0]),
                     all_rotations=delta(actual(both),average(placebo)),
                     gate_after_repair=delta(actual(both),actual(gen)))
        for k, v in terms.items():
            pairs.add("fork."+label+"."+k,b,line,v)
        pairs.add("step"+str(g), b,line,joint)
        pairs.add("fork."+label+".step"+str(g),b,line,joint)
        pairs.add("acceleration",b,line,tuple(2*(1 if g==4 else -1)*x for x in joint))

    observed = {k:v.report() for k,v in counts.items()}
    coverage = (all(row["harm"]["blocks"]>=8 and row["next_action"]["blocks"]>=4
                    for row in observed.values()) and observed["rollback"]["benefit"]["blocks"]>=8)
    future = (all(min(pairs.means("fork."+a+"."+k))>0 for a in NAMES for k in ("both","rotated"))
              and pairs.means("acceleration")[0]>0)
    return observed, coverage, future


def autonomous(index, pairs, donors, direct):
    events = {arm:Counts() for arm in LIVE}
    steps = {g:Counts() for g in range(1,5)}

    def annotate(record, log):
        b, g = record["b"], record["g"]
        h = val(record["audit"][0])
        lost = Q(record["gap"])>0
        action = record["choice"]
        metrics = dict(available=record["options"][2] is not None,
                       duplicate=record["options"][1] is None,
                       novel=record["candidate"] not in donors,
                       fallback=record["fallback"]>0,
                       profitable_return=action==2 and actual(record)[0]>h[0])
        for i,k in enumerate(NAMES):
            metrics[k] = i==action
            metrics["bad_"+k] = i==action and lost
            metrics["early_"+k] = i==action and lost and g<4
        log.add(b, **metrics)

    for (b,line,g,kind,arm,_,_), both in index.items():
        if kind!="live" or arm!="both":
            continue
        annotate(both,steps[g])
        value = actual(both)
        base = actual(index[b,line,g,kind,"neither",-1,0])
        for k in LIVE:
            r = index[b,line,g,kind,k,-1,0]
            current = actual(r)
            annotate(r,events[k])
            pairs.add(f"step{g}.{k}",b,line,current)
            if g>1:
                pairs.add("live."+k,b,line,current)
                pairs.add("over."+k,b,line,delta(value,current))
                pairs.add("improvement."+k,b,line,delta(current,base))
                gap = Q(r["regret"])/3
                space = current[0]+gap-val(r["audit"][0])[0]
                need(space >= 0)
                # Report these scalar costs separately, not as terminal contrasts.
                pairs.add("regret."+k,b,line,(gap,space))
        if g>1:
            for i, records in enumerate(direct):
                score = val(records[b][g-1])
                pairs.add("fixed."+str(i+1),b,line,score)
                pairs.add("over.fixed."+str(i+1),b,line,delta(value,score))
    logs = {k:v.report() for k,v in events.items()}
    row = logs["both"]
    natural = (row["profitable_return"]["rows"]>0 and
               all(row["early_"+k]["blocks"]>=4 for k in NAMES))
    useful = (all(min(pairs.means("over."+k))>0 for k in ("neither","hold","disabled","fixed.6"))
              and all(pairs.means("improvement."+k)[0]>0 for k in ("generate","approve")))
    return logs, [v.report() for v in steps.values()], natural, useful


def report(meta, rows):
    p = Paired()
    donors = {d for line in meta["donors"] for d in line}
    index = {tuple(r[k] for k in ("b","l","g","kind","arm","prior","shift")):r for r in rows}
    need(len(rows)==len(index)==5109)
    assigned, coverage, future = by_assignment(index, p, donors)
    live, counts, natural, useful = autonomous(index, p, donors, meta["direct"])
    passed = dict(coverage=coverage, future=future, natural=natural, useful=useful)
    need(passed == check_screen.compute(rows,meta["direct"][5]))
    metrics = p.intervals()
    costs = {}
    for k in LIVE:
        pair = metrics.pop("regret."+k)
        costs[k] = dict(regret=pair["value"], opportunity=pair["terminal"])
    for k, details in assigned.items():
        n = details["harm"]["rows"]
        d = details["assigned"]["rows"]
        for component in ("value","terminal"):
            item = metrics["fork."+k+".both"][component]
            item["mean_after_harm"] = None if not n else item["mean"]*d/n
    return dict(budget=meta["budget"], passed=passed, advance=all(passed.values()),
                assigned=assigned, live=live, steps=counts, estimates=metrics, costs=costs)
