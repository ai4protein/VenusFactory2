"""Development-only check of the attainable decision signal in article triage."""
from collections import Counter
from hashlib import sha256
from itertools import permutations
from math import exp, fsum, log
from fractions import Fraction
from pathlib import Path
from statistics import mean
import json

DIGEST = 'af301931edde39266e6e3cae78c20a36970d181580ca275df0aba63a21afe4ed'
P = Path(__file__).resolve().parent
SCALE = 10**12


def features(t, mode):
    tokens = t.split() if mode < 3 else t
    return {tuple(tokens[i:i+mode]) for i in range(len(tokens)-mode+1)}


def panel(data):
    ordered = sorted(data, key=lambda r: sha256(("vf-training-feasibility-1|"+r[0]).encode()).digest())
    fit, assess = ordered[:414], ordered[414:]
    assert len(fit) == 414 and len(assess) == 600
    outcomes = [r[2] for r in fit]
    prior = (1 + sum(outcomes)) / (len(fit)+2)
    scores = {"prior": [prior] * len(assess)}
    for mode in range(1, 5):
        groups = [Counter(),Counter()]
        refs = []
        for _, t, y in fit:
            doc = features(t, mode)
            refs.append(doc)
            groups[y].update(doc)
        vocab = set(groups[0]) | set(groups[1])
        norms = [sum(g.values())+len(vocab) for g in groups]
        weights = {w:log((groups[1][w]+1)*norms[0] / ((groups[0][w]+1)*norms[1])) for w in vocab}
        bayes, votes = [], []
        for _, t, _ in assess:
            doc = features(t, mode) & vocab
            odds = log(prior / (1-prior)) + fsum(weights[w] for w in sorted(doc))
            bayes.append(1/(1+exp(-max(-50,min(50,odds)))))
            # Squared cosine, omitting the query norm common to every reference.
            sim = [Fraction(len(row & doc)**2, len(row)) if row else Fraction(0) for row in refs]
            top = sorted(range(len(refs)), key=lambda k: -sim[k])[:15]
            votes.append((1 + sum(outcomes[i] for i in top))/17)
        scores[f"nb{mode}"] = bayes
        scores[f"knn{mode}"] = votes
    risks = {}
    for k, v in scores.items():
        losses = [round(SCALE*(max(.01,min(.99,p))-r[2])**2) for r,p in zip(assess,v,strict=True)]
        risks[k] = [sum(losses[j:j+10]) for j in range(0,600,10)]
    return risks


def classify(x,y):
    return "R" if x<=0 else ("A" if x+y>0 else "W")


def strategy(H,x,y,z):
    def trial(prior, allow=True):
        if prior+x<=0:
            return 0
        return y+(z if not allow or prior+x+y>0 else 0)
    return dict(initial=trial(0), history=trial(H), reject=0, unconditional=y+z,
                initial_continue=trial(0,False), history_continue=trial(H,False),
                inverted=trial(-H))


def avg_range(values):
    return {"mean":mean(values), "deletion":[min((sum(values)-v)/19 for v in values),
                                            max((sum(values)-v)/19 for v in values)]}


def analyze(costs):
    unit = 10*SCALE
    losses, forecasts, agreement = {}, {}, {}
    capacity = {k:{j:[] for j in ("positive","negative","zero")} for k in "RAW"}
    for a,b in permutations(costs,2):
        seq = [s-t for s,t in zip(costs[a],costs[b],strict=True)]
        for j in range(20):
            x,y,z = seq[3*j:3*j+3]
            H = sum(seq)-x-y-z
            action = classify(x,y)
            delta = {"R":y+z*(x+y>0), "A":-z, "W":z}[action]
            name = "positive" if delta>0 else "negative" if delta<0 else "zero"
            capacity[action][name].append((j,tuple(sorted([a,b]))))
            for k,v in dict(x=x,xy=(x+y)/2,h=H/57,zero=0,combined=(H+x+y)/59).items():
                forecasts.setdefault(k,[]).append(((v-z)/unit)**2)
                agreement.setdefault(k,[]).append((v*z>0,v*z<0))
            for key,v in strategy(H,x,y,z).items():
                losses.setdefault(key,[[] for _ in range(20)])[j].append(max(0,y,y+z)-v)
    support = {k:{name:dict(n=len(pairs),blocks=len({j for j,_ in pairs}),
                           pairs=len({q for _,q in pairs})) for name,pairs in stats.items()}
               for k,stats in capacity.items()}
    errors = {k:dict(mse=mean(values),same=sum(x for x,_ in agreement[k]),
                      opposite=sum(y for _,y in agreement[k])) for k,values in forecasts.items()}
    regret = {k:[mean(row)*50/unit for row in data] for k,data in losses.items()}
    effects = {}
    for k,l,r in [("history","initial","history"),("history_if_continue","initial_continue","history_continue"),
                  ("withdraw_initial","initial_continue","initial"),("withdraw_history","history_continue","history")]:
        effects[k]=avg_range([a-b for a,b in zip(regret[l],regret[r],strict=True)])
    return dict(support=support,forecast=errors,regret={k:avg_range(v) for k,v in regret.items()},
                effects=effects,coverage=all(v[s]["blocks"]>=10 for v in support.values() for s in ("positive","negative")),
                predictive=errors["h"]["mse"]<errors["zero"]["mse"])


def run():
    raw = (P/"train-private.json").read_bytes()
    assert sha256(raw).hexdigest()==DIGEST
    costs = panel(json.loads(raw))
    return dict(sha256=DIGEST,scale=SCALE,panel=costs,
                brier={k:sum(v)/600/SCALE for k,v in costs.items()},full=analyze(costs),
                restricted=analyze({k:v for k,v in costs.items() if k!="prior"}))


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,allow_nan=False,indent=2))
