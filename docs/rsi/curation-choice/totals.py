"""Pair decisions before estimation, retaining every policy and article block."""
from collections import Counter
from fractions import Fraction

from actions import BASES, ABLATIONS, REPEATS, changed
from episodes import costs
from corpus import need
from intervals import contrasts

ERRORS = ("harm_adopt","harm_revert","miss_adopt","miss_revert")
NAMES = ("hold","adopt","revert")
MEASURES = ("loss","read","regret","suboptimal",*ERRORS,*NAMES)


def consequences(episode):
    _,t = costs(episode)
    audit = episode[4:]
    menu = []
    for chosen,expense in enumerate(t):
        best = sorted(range(8),key=lambda i:-audit[i][chosen])[:2]
        item = dict(loss=expense,read=sum(audit[i][3] for i in best),
                    regret=expense-min(t),suboptimal=int(expense>min(t)))
        for j,k in enumerate(NAMES):
            item[k] = int(chosen==j)
            if j:
                item["harm_"+k] = max(expense-t[0],0) if chosen==j else 0
                item["miss_"+k] = max(expense-t[j],0)
        menu.append(item)
    return menu


def factor(k):
    return 1000 if k in ("loss","regret",*ERRORS) else 1


def audit(groups,actions):
    menus = [[consequences(e) for e in group] for group in groups]
    n = sum(map(len,menus))
    need(len(menus)>=2 and all(1<=len(g)<=3 for g in menus))
    profiles, cells = {}, {}
    for key,rows in actions.items():
        need(len(rows)==3 and all(len(row)==n and set(row)<={"0","1","2"} for row in rows))
        counts = Counter({k:0 for k in ("suboptimal",*ERRORS,*NAMES)})
        results = {k:[] for k in MEASURES}
        start = 0
        for group in menus:
            by_line = []
            for row in rows:
                selected = [menu[int(row[start+i])] for i,menu in enumerate(group)]
                for x in selected:
                    counts.update({k:int(x[k]>0) for k in counts})
                by_line.append({k:sum(q[k] for q in selected) for k in MEASURES})
            for k in MEASURES:
                results[k].append([Fraction(line[k],len(group)*factor(k)) for line in by_line])
            start += len(group)
        cells[key] = results
        profile = {k:round(float(sum(map(sum,vs))/(len(groups)*3)),9) for k,vs in results.items()}
        counts["decisions"] = 3*n
        profile["raw"] = dict(counts)
        profiles[key] = profile
    return profiles,cells


def terms():
    """All terms are coefficients of group costs or harm. Positive favors paired."""
    cases,requirements = {},{"decision":[],"sustained":[],"learning":[],"attribution":[]}
    def warm(g):
        return f"paired.{g}.warm"
    def B(g,arm="paired"):
        return [(1,f"{arm}.{g}.cold"),(-1,f"{arm}.{g}.warm")]
    def inverse(q):
        return [(-v,k) for v,k in q]
    def pairing(g):
        return [(Fraction(1,REPEATS),f"shuffle.{g}.{k}") for k in range(REPEATS)]+[(-1,warm(g))]
    def add(test,line,category=None,metric="loss"):
        need(test not in cases and sum(c for c,_ in line)==0)
        cases[test]=(metric,line)
        if category:
            requirements[category].append(test)
    def two(name,l,r,kind=None,metric="loss"):
        add(name,[(1,l),(-1,r)],kind,metric)

    two("from_start",warm(0),warm(4),"decision")
    for a in ("permuted","unaided"):
        two("vs_"+a,a+".4.warm",warm(4),"decision")
        add("learning_"+a,B(4)+inverse(B(4,a)),"learning")
    for k in BASES:
        two("vs_base."+k,"base."+k,warm(4),"decision")
    for g in range(1,5):
        two("step_"+str(g),warm(g-1),warm(g),"sustained")
        add("learning_step_"+str(g),B(g)+inverse(B(g-1)),"sustained")
    add("benefit_4",B(4),"learning")
    for g in (0,2):
        add("learning_"+str(g),B(4)+inverse(B(g)),"learning")
    two("vs_first","paired.4.first",warm(4),"learning")
    add("vs_shuffled",pairing(4),"learning")
    add("change_pairing",pairing(4)+inverse(pairing(0)),"learning")
    for key in ABLATIONS:
        two("vs_"+key,"drop."+key,warm(4),"attribution" if key.startswith("no_") else None)
    for k in ERRORS:
        two(k,warm(0),warm(4),"attribution",k)
    # Reading yield is a benefit. Invert the order relative to the losses.
    two("reading_change",warm(4),warm(0),metric="read")
    two("native_change","paired.0.native","paired.4.native")
    two("cold_change","paired.0.cold","paired.4.cold")
    return cases,requirements


def evaluate(task,groups,actions):
    from check_totals import check
    profiles,cells = audit(groups,actions)
    need(check(groups,actions,profiles))
    tests,rules = terms()
    values,switched = {},{}
    for name,(metric,coefficients) in tests.items():
        data = []
        for group in range(len(groups)):
            data.append([float(sum(c*cells[k][metric][group][i] for c,k in coefficients))
                         for i in range(3)])
        values[name] = data
        if len(coefficients)==2:
            left,right = [actions[k] for _,k in coefficients]
            switched[name] = changed(left,right)
    estimates = contrasts(task,values)
    checks = {k:all(estimates[name]["interval"][0]>0 for name in lst) for k,lst in rules.items()}
    checks["changed"] = all(switched["vs_no_"+k]>0 for k in ("adopt","revert","regret"))
    changes = {}
    for g in (0,4):
        base = actions[f"paired.{g}.warm"]
        changes[str(g)] = dict(
            cold=changed(base,actions[f"paired.{g}.cold"]),
            shuffled=[changed(base,actions[f"shuffle.{g}.{k}"]) for k in range(REPEATS)])
    return dict(groups=len(groups),episodes=sum(map(len,groups)),profiles=profiles,
                contrasts=estimates,switched=switched,changes=changes,
                checks=checks,passed=all(checks.values()),requirements=rules)
