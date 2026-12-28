"""Replay every displaced, installed and offered program under equal article budgets."""
from collections import Counter, defaultdict
from fractions import Fraction
import json
from math import fsum
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent/"revision-calibration"
sys.path[:0] = [str(PRIOR),str(HERE.parents[2]/"src")]
from rounds import act, need, Program, START, Stack, hits, pack, sha, save, validate
from agent.scientist.evidence_lab.program_audit import ROLES, errors, features, reassign, signature, winners
import oracle
del sys.path[:2]

ARCHIVE = "8a686a248637678503ab988d0787aba4c2f5c1ea75e7743e3e5d1975220611be"


def menus():
    raw = (PRIOR/"programs.json").read_bytes()
    need(sha(raw)==ARCHIVE)
    result = []
    for record in json.loads(raw)["lines"]:
        stack = Stack()
        need(stack.current==Program(record["programs"][0]))
        for g,d in enumerate(record["decisions"],1):
            need(d["status"]=="valid")
            rule = d["rule"]
            offer = Program(rule["program"])
            if g>1:
                options = (stack.current,offer,stack.previous)
                need(None not in options and len(set(options))==3)
                result.append((options,ROLES.index(rule["move"]),g,record["arm"],record["line"]))
            stack = stack.revise(rule["move"],offer)
            need(stack.current==Program(record["programs"][g]))
    need(len(result)==27)
    return result


def one(task,library,audit):
    need(type(task) is list and len(task)==3)
    for ranks,y in task:
        need(y is not None)
        validate(ranks,y)
    target,y = task[-1]
    pairs = {p:tuple(sorted(act(p,task,audit=audit).pair())) for p in
             dict.fromkeys(p for opts,*_ in library for p in opts)}
    control = [hits(pairs[START],y),*[hits(r[:2],y) for r in target]]
    block = []
    for m,(options,action,g,arm,line) in enumerate(library):
        choices = tuple(pairs[p] for p in options)
        predictors = features(choices,target,[p==START for p in options[1:]])
        outcomes = tuple(hits(pair,y) for pair in choices)
        block.append(dict(m=m,a=action,g=g,arm=arm,line=line,pairs=choices,
                          v=outcomes,features=predictors,fixed=control))
    return block


def subset(block,j,b,diverse):
    def order(row):
        h = sha(f"ordinary/{j}/{b}/{row['m']}".encode("ascii"))
        if not diverse:
            return h
        return -len(set(row["pairs"])),-sum(row["features"][:3]),h
    return min(block,key=order)


def flatten(panel,mode):
    need(mode in ("full","ordinary","diverse"))
    return [[r for b,block in enumerate(group) for r in
             (block if mode=="full" else [subset(block,j,b,mode=="diverse")])]
            for j,group in enumerate(panel)]


def mean(values):
    numbers = list(values)
    return fsum(numbers)/len(numbers)


def macro(panel,f):
    return mean(mean(f(r) for r in group) for group in panel)


def rounded(x):
    return round(x,9)


def action_stats(panel,role):
    result = {}
    for name,test in (
        ("sole_win",lambda r:winners(r["v"])==(role,)),
        ("sole_worst",lambda r:all(r["v"][role]<v for k,v in enumerate(r["v"]) if k!=role)),
        ("regret",lambda r:role not in winners(r["v"])),
        ("harm",lambda r:errors(r["v"])[role]>0)):
        cases = [[r for r in group if test(r)] for group in panel]
        taken = [[r for r in group if r["a"]==role] for group in cases]
        result[name] = dict(count=sum(map(len,cases)),journals=sum(map(bool,cases)),
                            exercised=sum(map(len,taken)),exposed=sum(map(bool,taken)))
    return result


def describe(panel):
    rows = [r for group in panel for r in group]
    count = len(rows)
    best = macro(panel,lambda r:max(r["v"]))
    fixed = [macro(panel,lambda r:r["v"][i]) for i in range(3)]
    menu_totals = defaultdict(lambda:[Fraction() for _ in range(3)])
    for group in panel:
        for r in group:
            for i,v in enumerate(r["v"]):
                menu_totals[r["m"]][i] += Fraction(v,len(group))
    tuned = float(sum(max(s) for s in menu_totals.values())/len(panel))
    return dict(rows=count,journals=len(panel),
                pairs=[sum(len(set(r["pairs"]))==k for r in rows) for k in (1,2,3)],
                values=[sum(len(set(r["v"]))==k for r in rows) for k in (1,2,3)],
                roles={name:action_stats(panel,i) for i,name in enumerate(ROLES)},
                historic=rounded(macro(panel,lambda r:r["v"][r["a"]])),
                constant=list(map(rounded,fixed)),oracle=rounded(best),
                ceiling=dict(keep=rounded(best-fixed[0]),role=rounded(best-max(fixed)),
                             by_menu=rounded(best-tuned)))


def gains(v):
    return (v[1]-v[0],v[2]-v[0])


def signs(seq):
    return tuple(int(x>0)-int(x<0) for x in seq)


def perturb(panel,within_menu):
    cases = [(j,r) for j,group in enumerate(panel) for r in group]
    donors,bound = reassign([j for j,r in cases],[r["m"] for j,r in cases],
                             [r["a"] for j,r in cases],[r["pairs"] for j,r in cases],
                             within_menu=within_menu)
    checks = {
        "triple":lambda r,v:v,
        "relative":lambda r,v:gains(v),
        "sign":lambda r,v:signs(gains(v)),
        "optimal":lambda r,v:winners(v),
        "mistake":lambda r,v:r["a"] not in winners(v)}
    changed = {key:[] for key in checks}
    by_menu = defaultdict(Counter)
    shifts = defaultdict(lambda:[0,0])
    crossed = defaultdict(lambda:[0,0])
    strata = defaultdict(list)
    for (j,r),d in zip(cases,donors,strict=True):
        other,s = cases[d]
        m,f = r["m"],r["features"]
        a,b = r["v"],s["v"]
        by_menu[m][a] += 1
        by_menu[m][b] -= 1
        key = (m,*f[:3],*signs(f[3:5]))
        strata[(m if within_menu else None,r["a"],signature(r["pairs"]))].append((j,r))
        for i,(x,y) in enumerate(zip(gains(a),gains(b),strict=True)):
            shifts[key][i] += x-y
            if j!=other:
                crossed[key][i] += x-y
        if j!=other:
            for k,func in checks.items():
                if func(r,a)!=func(r,b):
                    changed[k].append(j)
    different = sum(any(table.values()) for table in by_menu.values())
    need(not within_menu or different==0)
    effective = sum(any(x and y for x,y in zip(v,crossed[k],strict=True)) for k,v in shifts.items())
    possible = set()
    geometry = set()
    for group in strata.values():
        ids = {j for j,r in group}
        if len(ids)>1:
            for j,r in group:
                if len(set(r["pairs"]))>1:
                    geometry.add(j)
                    if any(j!=l and winners(r["v"])!=winners(s["v"]) for l,s in group):
                        possible.add(j)
    need(len(set(changed["optimal"]))<=len(possible)<=len(geometry))
    return dict(max_cross=bound,bins=len(shifts),changed_bins=effective,
                displayed_bins=sum(any(v) for v in shifts.values()),
                possible_journals=len(possible),geometry_journals=len(geometry),
                changed_menus=different,**{k:dict(n=len(v),journals=len(set(v))) for k,v in changed.items()})


def support(stats,panel):
    tests = {"total_journals":stats["journals"]>=24,
             "oracle_room":all(sum((sum((Fraction(max(r["v"])-r["v"][i]) for r in g),Fraction())/len(g)
                                    for g in panel),Fraction())>=Fraction(len(panel),50) for i in range(3)),
             "changed_journals":stats["same"]["optimal"]["journals"]>=8,
             "changed_bins":stats["same"]["changed_bins"]>=8}
    for role,r in stats["roles"].items():
        tests[role+"_win"] = r["sole_win"]["journals"]>=8
        tests[role+"_harm"] = r["harm"]["journals"]>=8
        tests[role+"_harm_exercised"] = r["harm"]["exposed"]>=8
    return dict(tests=tests,advance=all(tests.values()))


def compare(panel):
    from supervised import fit_predict
    controls = fit_predict(panel)
    reference = [[r["v"][0] for r in group] for group in panel]
    values = {name:[[r["v"][a] for r,a in zip(group,acts,strict=True)]
                    for group,acts in zip(panel,actions,strict=True)]
              for name,actions in controls.items()}
    for i,name in enumerate(("start","word","bigram","trigram","logistic")):
        values[name] = [[r["fixed"][i] for r in group] for group in panel]
    values["archived"] = [[r["v"][r["a"]] for r in group] for group in panel]
    values["keep"] = reference
    report = {}
    for k,by_group in values.items():
        diff = [mean(group)-mean(orig) for group,orig in zip(by_group,reference,strict=True)]
        leave_one = [(fsum(diff)-d)/(len(diff)-1) for d in diff]
        entry = dict(hits=rounded(mean(map(mean,by_group))),gain=rounded(mean(diff)),
                     omission=[rounded(min(leave_one)),rounded(max(leave_one))])
        if k in controls:
            entry["actions"] = [sum(g.count(i) for g in controls[k]) for i in range(3)]
        report[k] = entry
    return report


def reconcile(result,verified):
    for mode,data in verified.items():
        stats = result[mode]
        roles = [stats["roles"][role] for role in ROLES]
        need(data["rows"]==stats["rows"] and rounded(data["oracle"])==stats["oracle"])
        need(data["wins"]==[r["sole_win"]["count"] for r in roles])
        need(data["harms"]==[r["harm"]["count"] for r in roles])
        need(data["mistakes"]==[r["harm"]["exercised"] for r in roles])
        if mode!="full":
            need(data["same_optimal_changes"]==stats["same"]["optimal"]["n"])
            need(data["same_changed_journals"]==stats["same"]["optimal"]["journals"])
    need(set(verified)=={"full","ordinary","diverse"})


def limits(panel):
    def count(predicate):
        counts = [sum(any(predicate(r) for r in block) for block in group) for group in panel]
        return {"blocks":sum(counts),"journals":sum(map(bool,counts))}
    def changed(pairs,i):
        return len(set(pairs))>1 if i==0 else pairs[0]!=pairs[i]
    return {role:dict(
        possible_win=count(lambda r:r["pairs"].count(r["pairs"][i])==1),
        win=count(lambda r:winners(r["v"])==(i,)),
        possible_exercised_harm=count(lambda r:r["a"]==i and changed(r["pairs"],i)),
        exercised_harm=count(lambda r:r["a"]==i and errors(r["v"])[i]>0))
        for i,role in enumerate(ROLES)}


def study(blocks):
    from verify_cells import verify
    library = menus()
    need(len(blocks)>1 and all(blocks))
    panel = [[one(task,library,True) for task in group] for group in blocks]
    result = dict(menus=len(library),programs=len({p for opts,*_ in library for p in opts}),
                  distinct=len({opts for opts,*_ in library}),
                  moves=[sum(a==i for opts,a,*_ in library) for i in range(3)],
                  common_mix=sum(len({p.mix for p in opts})==1 for opts,*_ in library),
                  initial_restore=sum(opts[-1]==START for opts,*_ in library))
    for mode in ("full","ordinary","diverse"):
        screen = flatten(panel,mode)
        stats = describe(screen)
        if mode!="full":
            stats["same"] = perturb(screen,True)
            stats["pooled"] = perturb(screen,False)
        else:
            stats["comparators"] = compare(screen)
        result[mode] = stats
    result["criteria"] = support(result["ordinary"],flatten(panel,"ordinary"))
    result["limits"] = limits(panel)
    reconcile(result,verify(panel,[a for opts,a,*_ in library]))
    return result


if __name__=="__main__":
    if sys.argv[1:] not in (["--write"],["--check"]):
        raise SystemExit("Choose --write once or --check for offline reproduction")
    data = (HERE/"blocks.json").read_bytes()
    flow = json.loads((HERE/"flow.json").read_bytes())
    need(flow["panel"]==sha(data))
    blocks = json.loads(data)
    need(flow["journals"]==len(blocks) and flow["blocks"]==sum(map(len,blocks)))
    need(flow["flags"]==[sum(sum(t[k][1]) for g in blocks for t in g) for k in range(3)])
    out = study(blocks)
    path = HERE/"results.json"
    if sys.argv[1]=="--write":
        save(path,out)
    else:
        need(pack(out)==path.read_bytes())
    print(sha(pack(out)),out["criteria"])
