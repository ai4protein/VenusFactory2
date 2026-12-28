"""Attribute changes to the action actually taken, conditional on the recorded history."""
from collections import Counter
from fractions import Fraction as Q
from functools import lru_cache
import json

from cross import HERE, avg, diff, pair, inputs, stats
from experiment import digest, need

VALUES = "55b46952be729c258d61408a720a3624a31d558d232325ceea01376889959737"


def analyze():
    data = (HERE/"values.json").read_bytes()
    need(digest(data)==VALUES)
    scores = json.loads(data)
    meta, records = inputs()
    paths = [r for r in records if r["kind"]=="live" and r["arm"]=="both"]
    need(len(paths)==156)

    @lru_cache(maxsize=None)
    def outside(b, version):
        return avg(pair(v) for i,table in enumerate(scores[version]) if i!=b for v in table)

    def raw(b,g,code):
        # Pilot only, including candidates not proposed by the live arm.
        if (b,g,code) not in pilots:
            return None
        return sum(pilots[b,g,code])

    pilots = {}
    for r in records:
        for p,outcome in zip(r["options"],r["pilot"],strict=True):
            if p is not None:
                k = r["b"], r["g"], p
                need(pilots.setdefault(k,pair(outcome)) == pair(outcome))

    corrections = Counter()
    breakdown = {}
    for g in range(1,5):
        buckets = {}
        for r in paths:
            if r["g"]!=g:
                continue
            b,l = r["b"],r["l"]
            selected = r["choice"]
            menu = r["options"]
            base = menu[0]
            need(base==r["stack"][-1] and menu[selected]==r["after"][-1])
            change = diff(outside(b,menu[selected]),outside(b,base))
            buckets.setdefault(selected,[]).append(change)
            if not (g==3 and selected==2):
                continue
            actual = [Q(v) if v is not None else None for v in r["vote"]]
            pilot = [raw(b,g,code) for code in menu]
            donor = meta["donors"][l][g]
            unmodified = [pilot[0],None if donor in r["stack"] else raw(b,g,donor),pilot[2]]
            need(donor in r["stack"] or unmodified[1] is not None)

            def winner(values):
                return max((j for j,x in enumerate(values) if x is not None),key=values.__getitem__)

            need(winner(actual)==2)
            # Before changing either feedback channel the historical stack
            # is fixed. Repeating the whole trajectory is a different contrast.
            name = "same_without_either" if winner(unmodified)==2 else "different_without_either"
            corrections[name] += 1
            if sum(change)<0:
                corrections[name+"_harm"] += 1
            if winner(pilot)!=2:
                corrections["different_without_vote_correction"] += 1
            if donor!=r["candidate"]:
                corrections["candidate_rewritten"] += 1
            if r["gap"]!="0":
                corrections["harm_on_original"] += 1
            corrections["switch_"+str(winner(unmodified))] += 1

        stage = {}
        for action, values in buckets.items():
            summary = stats(values)
            summary["contribution"] = summary["per_pair"]*len(values)/39
            stage[("hold","accept","rollback")[action]] = summary
        need(sum(v["n"] for v in stage.values())==39)
        breakdown[str(g)] = stage
    return dict(changes=breakdown, third_returns=corrections)


if __name__=="__main__":
    print(json.dumps(analyze(),sort_keys=True))
