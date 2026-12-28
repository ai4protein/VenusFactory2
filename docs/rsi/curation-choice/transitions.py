"""Secondary action and program accounting independent of the joint test."""
from collections import Counter
from fractions import Fraction
from math import fsum

from corpus import need
from episodes import costs,pairs
from actions import apply,stacks
from totals import NAMES


def category(action,t):
    if t[action]==min(t):
        return "optimal"
    if not action:
        return "held"
    name = NAMES[action]
    return ("harmful_" if t[action]>t[0] else "outperformed_")+name


def partition(audits,actions):
    counts,weight,regret = Counter(),Counter(),Counter()
    refusal = Counter()
    index = 0
    for group in audits:
        denominator = len(audits)*len(group)*3
        for t in group:
            for row in actions:
                choice = int(row[index])
                code = category(choice,t)
                delta = t[choice]-min(t)
                counts[code] += 1
                weight[code] += Fraction(1,denominator)
                regret[code] += Fraction(delta,1000*denominator)
                if code=="held":
                    best = NAMES[t.index(min(t))]
                    counts["best_"+best] += 1
                    refusal[best] += Fraction(delta,1000*denominator)
            index += 1
    need(sum(weight.values())==1)
    need(sum(refusal.values())==regret['held'])
    return dict(counts=counts,rate=rounded(weight),regret=rounded(regret),missed_best=rounded(refusal),
                overall=round(float(sum(regret.values())),9))


def rounded(data):
    return {k:round(float(v),9) for k,v in data.items()}


def transitions(audits,old,new):
    count,impact,all_moves = {},Counter(),Counter()
    index = 0
    by_line = Counter({j:0 for j in range(3)})
    for group in audits:
        denom = 1000*len(audits)*len(group)
        for t in group:
            for j in range(3):
                left,right = int(old[j][index]),int(new[j][index])
                gain = t[left]-t[right]
                key = NAMES[left]+"_to_"+NAMES[right]
                reason = ("unchanged" if left==right else "improved" if gain>0 else
                          "harmed" if gain<0 else "tied")
                count.setdefault(key,Counter())[reason] += 1
                all_moves[reason] += 1
                impact[key] += Fraction(gain,3*denom)
                by_line[j] += Fraction(gain,denom)
            index += 1
    need(sum(impact.values())==sum(by_line.values())/3)
    return dict(counts=count,moves=all_moves,contributions=rounded(impact),
                gain=round(float(sum(impact.values())),9),
                by_line=[round(float(by_line[j]),9) for j in range(3)])


def crossed(audits,versions):
    """Compute exact costs in both orders for the same targets."""
    index = 0
    totals = [Fraction() for _ in range(4)]
    for group in audits:
        denom = 1000*len(audits)*len(group)*3
        for t in group:
            for i,entries in enumerate(versions):
                totals[i] += Fraction(sum(t[int(row[index])] for row in entries),denom)
            index += 1
    a,b,c,d = totals
    return dict(losses=[round(float(v),9) for v in totals],
                **rounded(dict(program=(a-c+b-d)/2,memory=(a-b+c-d)/2,overall=a-d,
                               program_old_bank=a-c,program_new_bank=b-d)))


def secondary(groups,dev,programs,actions,report):
    audits = [[costs(e)[1] for e in group] for group in groups]
    screens = [s for s,_ in pairs(groups)]
    paths = stacks(programs)
    waves = list(map(pairs,dev))
    bank = [[]]
    for batch in waves:
        bank.append(bank[-1]+batch)
    def column(g,k):
        return [apply(screens,paths["paired",i][g],bank[k]) for i in range(3)]

    names = ("from_start","vs_permuted","vs_unaided","learning_0","vs_shuffled")
    omit = {}
    for name in names:
        v = report["contrasts"][name]["writers"]
        omit[name] = [round(fsum(q for j,q in enumerate(v) if j!=i)/2,9) for i in range(3)]
    detail,steps = {},[]
    for g in range(5):
        for mode in ("warm","native"):
            key = f"paired.{g}.{mode}"
            detail[key] = partition(audits,actions[key])
            need(detail[key]["overall"]==report["profiles"][key]["regret"])
        if not g:
            continue
        prev = actions[f"paired.{g-1}.native"]
        current = actions[f"paired.{g}.native"]
        versions = [prev,column(g-1,g),column(g,g-1),current]
        split = crossed(audits,versions)
        need(split["losses"][0]==report["profiles"][f"paired.{g-1}.native"]["loss"])
        need(split["losses"][3]==report["profiles"][f"paired.{g}.native"]["loss"])
        fixed = transitions(audits,actions[f"paired.{g-1}.warm"],actions[f"paired.{g}.warm"])
        native = transitions(audits,prev,current)
        need(abs(fixed["gain"]-report["contrasts"][f"step_{g}"]["gain"])<2e-9)
        need(native["gain"]==split["overall"])
        writers = [crossed(audits,[[v[i]]*3 for v in versions]) for i in range(3)]
        steps.append(dict(wave=g,warm=fixed,native=native,crossed=split,writers=writers))
    return dict(omit=omit,partitions=detail,steps=steps)
