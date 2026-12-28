"""Paired release comparisons with the held endpoint opened once per frozen library."""
from collections import Counter
from functools import lru_cache
from random import Random

from compare import ARMS, FIXED, DEFAULT, Program, batches, cases, rows, SCALE
from frame import cost, need

# Cost units accommodate a nine-paper pooled forecast in elevenths.
UNIT = SCALE*121
CONTROL = ("always","never","screen","mean","smooth","pooled")
DRAWS = 32


def summary(r, target):
    z = target[3]
    g = cost(r["b"],z)-cost(r["r"],z)
    return dict(loss=r["loss"]*121, prediction=r["prediction"], vote=r["restore"],
                opportunity=r["r"]!=r["b"], n=r["n"],miss=r["miss"],wrong=r["wrong"],gain=g)


@lru_cache(maxsize=32768)
def scores(program,history,targets,mode):
    return tuple(summary(r,t) for r,t in zip(cases(program,history,targets,mode),targets,strict=True))


def total(samples):
    return sum(r["loss"] for r in samples)


def baselines(history,targets,mode):
    need(mode in ("recent","shrink"))
    support = cases(DEFAULT,(),history,mode)
    output = dict.fromkeys(CONTROL,0)
    for (x,y,t,z),vote in zip(targets,cases(DEFAULT,(),targets,mode),strict=True):
        r,b = vote["r"],vote["b"]
        keep = [i for i,item in enumerate(support) if (item["d"]>0)==(vote["d"]>0)]
        def gain(n):
            return cost(b,n)-cost(r,n)
        signed = [cost(support[i]["b"],history[i][3])-cost(support[i]["r"],history[i][3])
                  for i in keep]
        # Evaluate the current pair under a pseudo-triplet and the matched outcomes.
        smooth = gain(t)+sum(gain(history[i][3]) for i in keep)
        choices = (True,False,vote["d"]>0,sum(signed)>0,smooth>0)
        for key,restore in zip(CONTROL[:-1],choices,strict=True):
            output[key] += cost(r if restore else b,z)*121
        p = x+y+t+1
        output["pooled"] += (z*(11-p)**2+(3-z)*p*p)*14400
    return output


def paths(records):
    process = {}
    for row in records:
        line,arm = row["line"],row["arm"]
        values = [row["start"]]+[entry["active"] for entry in row["updates"]]
        need(len(values)==5)
        for g,item in enumerate(values):
            process[arm,line,g] = Program(item)
    need(len(process)==45)
    return process


@lru_cache(maxsize=1)
def mappings():
    rng = Random(261931)
    maps = []
    for _ in range(DRAWS):
        order = list(range(6))
        rng.shuffle(order)
        maps.append(tuple(order))
    return maps


def transform(history):
    for indices in mappings():
        yield tuple((*r[:3],history[j][3]) for r,j in zip(history,indices,strict=True))


def distort(program,group):
    memory,targets = group
    real = scores(program,memory,targets,"recent")
    losses = hits = 0
    different = set()
    for changed in transform(memory):
        # Use no unbounded in-memory cache for this perturbation.
        alternate = cases(program,changed,targets,"recent")
        losses += 121*sum(x["loss"] for x in alternate)
        for i,(a,b) in enumerate(zip(real,alternate,strict=True)):
            if a["prediction"]!=b["prediction"]:
                hits += 1
                different.add(i)
    return losses,hits,len(different)


def units(value,count):
    return round(value*1000/(UNIT*6*count),9)


@lru_cache(maxsize=2)
def resamples(n):
    rng = Random(260414)
    return tuple(tuple(rng.randrange(n) for _ in range(n)) for _ in range(20000))


def effect(lines, repeat=1):
    need(len(lines)==3 and repeat in (1,DRAWS))
    values = tuple(map(sum,zip(*lines,strict=True)))
    n = len(values)
    need(20<=n<=64)
    samples = sorted(sum(map(values.__getitem__,idx)) for idx in resamples(n))
    mean = sum(values)
    return dict(gain=units(mean,3*n*repeat),
                interval=[units(samples[k],3*n*repeat) for k in (500,19499)],
                drop=[units(mean-d,3*(n-1)*repeat) for d in (max(values),min(values))],
                writers=[units(sum(v),n*repeat) for v in lines],
                affected=sum(v!=0 for v in values),sums=list(values),repeat=repeat)


def group_summary(program,group,mode):
    h,t = group
    hot,base = scores(program,h,t,mode),scores(program,(),t,mode)
    stats = Counter()
    for now,blank in zip(hot,base,strict=True):
        stats["decisions"] += 1
        stats["changed"] += int(now["prediction"]!=blank["prediction"])
        stats["matched_history"] += int(now["n"]>0)
        stats["opportunity"] += int(now["opportunity"])
        for k in ("miss","wrong"):
            stats[k+"_exposed"] += int(now[k]!=0)
            stats[k+"_usable"] += int(now[k]!=0 and now["opportunity"])
        vote,gain = now["vote"],now["gain"]
        tag = "restore" if vote else "hold"
        tag += "_neutral" if not gain else "_right" if vote==(gain>0) else "_error"
        stats[tag] += 1
    return total(hot),total(base),stats


def analyze(tracks,groups,mode):
    n = len(groups)
    info = {}
    results = {}
    for key,p in tracks.items():
        hot,cold,counts = zip(*(group_summary(p,block,mode) for block in groups),strict=True)
        info[key] = dict(warm=hot,cold=cold)
        results[key] = dict(warm=sum(hot),cold=sum(cold),counts=dict(sum(counts,Counter())))
    profiles = {}
    for arm in ARMS:
        waves = []
        for g in range(5):
            parts = [results[arm,i,g] for i in range(3)]
            waves.append(dict(warm=units(sum(p["warm"] for p in parts),3*n),
                              cold=units(sum(p["cold"] for p in parts),3*n),
                              counts=dict(sum((Counter(p["counts"]) for p in parts),Counter()))))
        profiles[arm] = waves

    def contrast(*terms):
        return effect([[sum(sign*info[arm,i,g][method][j] for sign,arm,g,method in terms)
                        for j in range(n)] for i in range(3)])
    paired = "paired"
    primary = {"from_start":contrast((1,paired,0,"warm"),(-1,paired,4,"warm"))}
    diagnostics = {"cold_gain":contrast((1,paired,0,"cold"),(-1,paired,4,"cold"))}
    for arm in ARMS[1:]:
        primary["warm_"+arm] = contrast((1,arm,4,"warm"),(-1,paired,4,"warm"))
    if mode!="own":
        def advantage(arm,g,sign=1):
            return ((sign,arm,g,"cold"),(-sign,arm,g,"warm"))
        primary["calibration"] = contrast(*advantage(paired,4))
        for g in (0,2):
            primary["learning_since_"+str(g)] = contrast(*advantage(paired,4),*advantage(paired,g,-1))
        for arm in ARMS[1:]:
            primary["learning_"+arm] = contrast(*advantage(paired,4),*advantage(arm,4,-1))
        for g in range(1,5):
            primary["step_"+str(g)] = contrast((1,paired,g-1,"warm"),(-1,paired,g,"warm"))
        references = [baselines(h,t,mode) for h,t in groups]
        for name in CONTROL:
            primary["versus_"+name] = effect([
                [v[name]-info[paired,i,4]["warm"][j] for j,v in enumerate(references)]
                for i in range(3)])
        diagnostics["baselines"] = {name:units(sum(x[name] for x in references),n)
                                     for name in CONTROL}
    if mode=="recent":
        differences, changes, affected = [],0,0
        for i in range(3):
            line = []
            for j,group in enumerate(groups):
                total_,changed,count = distort(tracks[paired,i,4],group)
                line.append(total_-DRAWS*info[paired,i,4]["warm"][j])
                changes += changed
                affected += count
            differences.append(line)
        primary["content"] = effect(differences,DRAWS)
        diagnostics["shuffled"] = dict(predictions_changed=changes,targets_by_writer=affected)
    differences = {}
    for arm in ARMS[1:]:
        different = 0
        for i in range(3):
            for h,t in groups:
                def pred(label):
                    return scores(tracks[label,i,4],h,t,mode)
                different += sum(a["prediction"]!=b["prediction"]
                                 for a,b in zip(pred(paired),pred(arm),strict=True))
        differences[arm] = different
    passed = all(q["interval"][0]>0 for q in primary.values()) and all(differences.values())
    return dict(profiles=profiles,contrasts=primary,diagnostics=diagnostics,
                forecast_disagreements=differences,passed=passed)


def hindsight(records,groups):
    # All upgrade alternatives are evaluated on the same held groups.
    result = []
    for row in records:
        stack = [Program(row["start"])]
        checks = []
        for item in row["updates"]:
            options = dict(hold=stack[-1])
            if len(stack)>1:
                options["return"] = stack[-2]
            if item["submitted"] is not None:
                options["adopt"] = Program(item["submitted"])
            choice = item["choice"]
            if choice=="adopt":
                stack.append(options["adopt"])
            if choice=="return":
                stack.pop()
            need(stack[-1].to_data()==item["active"])
            costs = {key:sum(total(scores(p,h,t,m)) for m in ("own","recent") for h,t in groups)
                     for key,p in options.items()}
            current = costs["hold" if choice=="failed" else choice]
            checks.append(dict(choice=choice,gain=units(costs["hold"]-current,2*len(groups)),
                               regret=units(current-min(costs.values()),2*len(groups))))
        result.append(dict(arm=row["arm"],line=row["line"],actions=checks))
    return result


def evaluate(programs,held,group_count):
    need(set(held)=={"title","access"})
    tracks = paths(programs)
    answers = {}
    for endpoint in ("title","access"):
        need(len(held[endpoint])==group_count)
        groups = [batches(rows(item,12))[0] for item in held[endpoint]]
        answers[endpoint] = dict(results={m:analyze(tracks,groups,m) for m in FIXED},
                                 approvals=hindsight(programs,groups))
    return answers
