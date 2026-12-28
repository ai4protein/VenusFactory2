"""Prespecified opportunity and information checks. No LLM calls."""
from fractions import Fraction as F
import sys
from panels import (ACTIONS, HERE, PARENTS, START, THRESHOLD, feedback,
                    load, mean, need, pack, paired, save, sha)


def marked(values,role):
    best = min(values.values())
    if role not in values:
        return False,False
    win = min(v for k,v in values.items() if k!=role)-values[role]>=THRESHOLD
    harm = (values["keep"]-best if role=="keep" else values[role]-values["keep"])>=THRESHOLD
    return win,harm


def winners(values):
    return {a for a,x in values.items() if x==min(values.values())}


def comparator(journal,prior,k):
    probs,truth = journal[k]
    local = (sum(truth[:4])+2*F(prior[k],1000000))/6
    offset = (sum(truth[:4])-sum(F(x,1000000) for x in probs[:4]))/6
    losses = []
    for p,y in zip(probs[12:],truth[12:],strict=True):
        word = F(p,1000000)
        offer = min(1,max(0,word+offset))
        losses.append([(pred-y)**2 for pred in (word,local,offer,(word+local+offer)/3)])
    return [float(sum(col)/4) for col in zip(*losses,strict=True)]


def count(panel,waves,k):
    total = {tag:[0,0,0] for tag in ("win","harm","exercised")}
    specific = [[0]*3 for _ in PARENTS]
    changed = altered = available = 0
    base,oracle = [],[]
    journal_rows = [g for group in panel["waves"] for g in group]
    for wave in waves:
        for true,reassigned in wave:
            for original,donor in zip(true,reassigned,strict=True):
                flags = {tag:set() for tag in total}
                individual = [set() for _ in PARENTS]
                different = flipped = displaced = False
                for event,other in zip(original[k],donor[k],strict=True):
                    need(event.screen==other.screen)
                    a,b = event.losses_by_action(),other.losses_by_action()
                    chosen = [event.screen.parent_choice(p) for p in PARENTS]
                    moves = set(chosen)
                    for role in a:
                        w,h = marked(a,role)
                        if w:
                            flags["win"].add(role)
                        if h:
                            flags["harm"].add(role)
                            if role in moves:
                                flags["exercised"].add(role)
                                for taken,seen in zip(chosen,individual,strict=True):
                                    if taken==role:
                                        seen.add(role)
                    different |= winners(a)!=winners(b)
                    flipped |= any((m in winners(a))!=(m in winners(b)) for m in moves)
                    displaced |= "restore" in a
                for tag,options in flags.items():
                    for role in options:
                        total[tag][ACTIONS.index(role)] += 1
                for counts,seen in zip(specific,individual,strict=True):
                    for role in seen:
                        counts[ACTIONS.index(role)] += 1
                changed += different
                altered += flipped
                available += displaced
                base.append(comparator(journal_rows[len(base)],panel["prior"],k))
                oracle.append(mean(map(float,(min(v.losses) for v in original[k]))))
    means = [mean(col) for col in zip(*base,strict=True)]
    return dict(total,specific=specific,best_changed=changed,regret_changed=altered,displaced=available,
                room=min(means)-mean(oracle),baselines=means,oracle=mean(oracle))


def inspect(panel):
    from verify_screen import verify
    waves = paired(panel)
    numeric = [count(panel,waves,k) for k in range(2)]
    alternate = verify(panel)
    for first,second in zip(numeric,alternate,strict=True):
        for key in ("best_changed","regret_changed","win","harm","exercised","specific"):
            need(first[key]==second[key])
        need(abs(first["room"]-second["room"])<1e-10)
    halves = [[len(half[0]) for half in wave] for wave in waves]
    displays = [[sha(pack(feedback(START,w,arm))) for arm in ("matched","reassigned")]
                for w in waves]
    criteria = dict(total=sum(map(sum,halves))>=160,halves=min(map(min,halves))>=20,
                    visible=all(a!=b for a,b in displays))
    for k,info in enumerate(numeric):
        for key,bound in (("best_changed",20),("regret_changed",20),("room",0.002)):
            criteria[f"{k}_{key}"] = info[key]>=bound
        for key,bound in (("win",12),("harm",12),("exercised",8)):
            for role,n in zip(ACTIONS,info[key],strict=True):
                criteria[f"{k}_{role}_{key}"] = n>=bound
        for i,role in enumerate(ACTIONS):
            criteria[f"{k}_{role}_within_parent"] = max(v[i] for v in info["specific"])>=8
        for key in ("room","oracle"):
            info[key] = round(info[key],12)
        info["baselines"] = [round(v,12) for v in info["baselines"]]
    return dict(halves=halves,displays=displays,endpoints=numeric,
                conditions=criteria,advance=all(criteria.values()))


if __name__=="__main__":
    need(len(sys.argv)==3 and sys.argv[1] in ("--write","--check"))
    results = inspect(load(sys.argv[2]))
    path = HERE/"support.json"
    if sys.argv[1]=="--write":
        save(path,results)
    need(path.read_bytes()==pack(results))
    print(results["advance"],sha(pack(results)))
