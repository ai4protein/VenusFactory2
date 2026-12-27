"""Common-input experiments on a frozen evaluation panel."""
from itertools import product
from functools import lru_cache
import math

import episodes as e
import learning as l
import writing as w
import challenge
from tally import need


CHECKPOINTS = (1,3,5)


def ranker(p):
    return dict(l.START,base=p["base"],pairs=p["pairs"])


def assemble(first,last,bits):
    """Factor order is static ranking including products, update, review."""
    need(bits in tuple(product((0,1),repeat=3)),"factor levels")
    pair = first,last
    rank,updater,gate = (pair[b] for b in bits)
    return dict(gate,base=rank["base"],pairs=rank["pairs"],update=updater["update"])


def prior_history(path):
    """Only fixed default actions on the shared prefix are visible here."""
    ledger = e.Ledger(learn=False)
    out = []
    for j,r in enumerate(path):
        tag = e.Comparison(e.key("common",j),e.key("fixed"),e.key("initial"))
        ledger,result = e.episode(ledger,tag,r["prefix"])
        need(e.details(result)=={k:r[k] for k in e.details(result)},"default behavior")
        out.append((tuple(r["solo"]),result))
    return tuple(out)


def once(proposal,initial,history):
    start = ranker(initial)
    revised = dict(start,update=proposal["update"])
    return dict(start,base=list(l.weights(revised,history)))


def frozen_programs(history):
    need(len(history)==5,"all generations required")
    programs = {l.fingerprint(l.START):l.START}
    result = {}
    active = {(a,i):l.fingerprint(l.START) for a in w.ARMS for i in w.LINES}
    for g,year in enumerate(history,1):
        need(set(year)==set(w.ARMS) and all(len(lines)==6 for lines in year.values()),"line coverage")
        for arm in w.ARMS:
            for i,row in enumerate(year[arm]):
                p = row["program"]
                if p is not None:
                    programs[l.fingerprint(p)] = p
                need(row["installed"] in programs,"unknown installed program")
                eligible = {active[arm,i]}
                if p is not None:
                    eligible.add(l.fingerprint(p))
                need(row["installed"] in eligible,"outside lineage")
                active[arm,i] = row["installed"]
                if g in CHECKPOINTS:
                    result[g,arm,i] = (p or l.START,programs[row["installed"]],p is not None)
    for i in w.LINES:
        need(all(result[1,a,i]==result[1,"linked",i] for a in w.ARMS),"different G1")
    return result


def offers(programs,line,omit_source=False):
    sources = [i for i in w.LINES if i!=line and not (omit_source and i==(line+1)%6)]
    for i in sources:
        for g in CHECKPOINTS:
            arms = w.ARMS[:1] if g==1 else w.ARMS
            for arm in arms:
                weight = 1/(len(sources)*len(CHECKPOINTS)*len(arms))
                yield programs[g,arm,i][0],weight


def average(points):
    return math.fsum(points)/len(points)


def gate_effects(challenges,*,by_block=False):
    """Keep blockwise differences to assess deletion of fixed evaluation units."""
    need(math.isclose(math.fsum(wt for _,wt in challenges),1),"offer weights")
    out = {}
    for attr in ("prior_fit","prior_fixed","default_fit","default_fixed","prior_selected"):
        n = len(challenges[0][0][attr])
        payoff = [math.fsum(res[attr][i]["realized"]*wt for res,wt in challenges)/(4*l.UNIT)
                  for i in range(n)]
        loss = [math.fsum(sum(res[attr][i]["costs"])*wt for res,wt in challenges)/(4*l.UNIT)
                for i in range(n)]
        out[attr] = dict(payoff=payoff,loss=loss)
        if by_block:
            blocks = []
            for i in range(n):
                for j in range(4):
                    total = math.fsum(res[attr][i]["prefix"][j]*wt for res,wt in challenges
                                      if 0<j<=res[attr][i]["action"])
                    blocks.append(total/l.UNIT)
            need(math.isclose(average(blocks),average(payoff),abs_tol=1e-12),"block decomposition")
            out[attr]["blocks"] = blocks
    return out


def moments(path):
    return dict(forced=average([sum(r["prefix"])/(4*l.UNIT) for r in path]),
                realized=average([r["realized"]/(4*l.UNIT) for r in path]),
                loss=average([sum(r["costs"])/(4*l.UNIT) for r in path]))


def experiment(panel,history):
    r,width,tick = e.blocks(panel)
    half = 2*r
    versions = frozen_programs(history)
    paths = {}
    pool = {}
    challenges = {}

    def path(p):
        pid = l.fingerprint(p)
        if pid not in paths:
            paths[pid] = e.lower(panel,p)
            pool[pid] = p
        return pid

    @lru_cache(maxsize=None)
    def static(k):
        base = pool[k]
        return e.lower(panel,base,adapt=False,relearn=False,prior=l.Policy())

    def fixed(p):
        k = path(ranker(p))
        return static(k)

    def update_score(p,start):
        common = fixed(start)
        changed = once(p,start,prior_history(common[:half]))
        later = fixed(changed)
        differences = [x-y for a,b in zip(later[half:],common[half:],strict=True)
                       for x,y in zip(a["prefix"],b["prefix"],strict=True)]
        return dict(before=path(ranker(start)),after=path(changed),
                    gains=differences,mean=average(differences)/l.UNIT)

    def review_score(p,candidates):
        vote = l.policy(p)
        results = []
        for start,weight in candidates:
            k = path(ranker(start))
            test = e.key("gate",k,p["review"],p["cuts"],p["penalty"])
            if test not in challenges:
                stages = [a["prefix"] for a in static(k)]
                challenges[test] = challenge.compare(stages,vote)
            results.append((challenges[test],weight))
        return gate_effects(results,by_block=True)

    rows = []
    onset = path(l.START)
    for (g,a,i),(proposal,installed,valid) in versions.items():
        if g==1 and a!=w.ARMS[0]:
            continue
        for kind,current in (("submitted",proposal),("installed",installed)):
            original = versions[1,a,i][int(kind=="installed")]
            pid = path(current)
            effects = {"".join(map(str,b)):path(assemble(original,current,b))
                       for b in product((0,1),repeat=3)}
            fixed_prior = e.lower(panel,current,relearn=False)
            default = e.lower(panel,current,prior=l.Policy())
            no_update = e.lower(panel,current,adapt=False)
            rows.append(dict(generation=g,arm=a,line=i,kind=kind,valid=valid,program=pid,
                             actual=moments(paths[pid]),static=moments(no_update),
                             fixed_review=moments(fixed_prior),default_review=moments(default),
                             common=update_score(current,l.START),
                             line_start=update_score(current,versions[1,a,i][0]),
                             gate=review_score(current,offers(versions,i)),
                             reduced=review_score(current,offers(versions,i,True)),
                             initial=review_score(current,[(l.START,1.)]),factors=effects))
    return dict(episodes=4*r,width=width,initial=onset,rows=rows,programs=pool,paths=paths)


def indicators(row,gate="gate",update="common"):
    scores = row[gate]
    realized = average(scores["prior_fit"]["payoff"])
    base = average(scores["prior_fixed"]["payoff"])
    default = average(scores["default_fit"]["payoff"])
    return dict(update=row[update]["mean"],calibration=realized-base,absolute=realized,
                over_default=realized-default,prior=base,default=default,
                loss=average(scores["prior_fit"]["loss"]),actual=row["actual"]["realized"],
                forced=row["actual"]["forced"],selected=average(scores["prior_selected"]["payoff"]))


def profile(rows,kind="submitted",gate="gate",update="common",lines=w.LINES):
    tbl = {}
    for p in rows:
        if p["kind"]==kind:
            k = p["generation"],p["arm"],p["line"]
            need(k not in tbl,"checkpoint duplicate")
            tbl[k] = indicators(p,gate,update)
    result = {}
    for a in w.ARMS:
        stats = {}
        for g in CHECKPOINTS:
            group = [tbl[g,w.ARMS[0] if g==1 else a,i] for i in lines]
            stats[str(g)] = {k:average([v[k] for v in group]) for k in group[0]}
        result[a] = stats
    return result


def contrasts(profiles):
    """Prespecified positive adjacent changes and differences in changes."""
    out = {}
    for name in ("update","calibration","absolute"):
        for earlier,later in (("1","3"),("3","5")):
            d = {a:data[later][name]-data[earlier][name] for a,data in profiles.items()}
            prefix = f"{name}_{earlier}_{later}"
            out[prefix] = d["linked"]
            for arm in w.ARMS[1:]:
                out[prefix+"_vs_"+arm] = d["linked"]-d[arm]
        out[name+"_5"] = profiles["linked"]["5"][name]
    out["over_default_5"] = profiles["linked"]["5"]["over_default"]
    need(len(out)==28,"contrast family")
    return out
