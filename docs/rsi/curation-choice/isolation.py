"""Diagnostic limits of the historical summary, separate from locked tests."""
from collections import Counter
from copy import deepcopy
from random import Random

from actions import ABLATIONS, apply, mask, stacks
from corpus import need
from episodes import first, costs, pairs, Gate
from evidence_lab.curation_memory import ApprovalMemory
from transitions import transitions


def within_stratum(waves):
    altered = deepcopy(waves)
    count = 0
    for j,closed in enumerate(waves):
        for w in range(3):
            ix = [i for i,(s,_) in enumerate(closed) if first(s)==w]
            visits = ix.copy()
            Random(14123+10*j+w).shuffle(visits)
            for i,k in zip(ix,visits,strict=True):
                altered[j][i][1] = list(closed[k][1])
                count += int(closed[i][1]!=closed[k][1])
    return [v for wave in altered for v in wave],count


def isolation(groups,dev,programs,actions):
    paths = stacks(programs)
    screens = [s for s,_ in pairs(groups)]
    audits = [[costs(e)[1] for e in group] for group in groups]
    waves = [pairs(w) for w in dev]
    bank = [v for wave in waves for v in wave]
    swapped,count = within_stratum(waves)
    memory = ApprovalMemory(bank)
    need(memory==ApprovalMemory(swapped))
    checked = 0
    for (arm,i),versions in paths.items():
        for g,rule in enumerate(versions):
            compiled = Gate(rule)
            row = "".join(str(memory.choose(compiled,s)) for s in screens)
            need(row==actions[f"{arm}.{g}.warm"][i])
            checked += len(row)
    diagnostics = {}
    for j,name in ((1,"adopt"),(2,"revert")):
        suppressed = ApprovalMemory(bank,exclude=j)
        replacement = deepcopy(bank)
        perturbed = deepcopy(bank)
        for (_,t),(_,q) in zip(replacement,perturbed,strict=True):
            t[j] = t[0]
            q[j] = 1000000-q[j]
        need(suppressed==ApprovalMemory(perturbed,exclude=j))
        key = "no_"+name
        formerly = actions["drop."+key]
        current = []
        for i in range(3):
            rule = paths["paired",i][4]
            other = mask(rule, ABLATIONS[key])
            v = Gate(rule)
            row = "".join(str(suppressed.choose(v,s)) for s in screens)
            need(row==apply(screens,other,replacement))
            need(all(a==b or first(s)==j for a,b,s in zip(formerly[i],row,screens,strict=True)))
            current.append(row)
        diagnostics[name] = dict(
            choices=current,
            intact_over_removed=transitions(audits,current,actions["paired.4.warm"]),
            masked_over_removed=transitions(audits,current,formerly))
    return dict(identical=checked,swapped=count,training_winners=Counter(str(first(s)) for s,_ in bank),
                screened_winners=Counter(str(first(s)) for s in screens),suppression=diagnostics)
