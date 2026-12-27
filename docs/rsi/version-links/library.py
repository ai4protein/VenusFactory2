"""Assess the coverage and calibration of fixed recommendations in a title-limited library."""
from collections import Counter
from hashlib import sha256
from math import fsum
import json

import ceilings
from competence import fit, predict, METHODS
from narrow import build
from reader import BASE, PRIVATE, wire, digest, require, save


def classify(rows, probabilities):
    n = len(rows)
    require(n and n==len(probabilities) and all(type(p) in (int,float) and 0<=p<=1
                                               for p in probabilities),"probability output")
    require(all(x["nonempty"] or p==0 for x,p in zip(rows,probabilities)),"empty list")
    hits = [bool(x["correct"]) for x in rows]
    decisions = [p>0.5 for p in probabilities]
    wrong = {i for i in range(n) if hits[i]!=decisions[i]}
    false_match = sum(decisions[i] for i in wrong)
    loss = fsum((p-y)**2 for p,y in zip(probabilities,hits))/n
    ranked = sorted((i for i,row in enumerate(rows) if row["nonempty"]),
                    key=lambda i:(abs(probabilities[i]-.5),rows[i]["q"]))
    budget = n//10
    reviewed = ranked[:budget]
    covered = len(wrong.intersection(reviewed))
    maximum = min(budget,len(wrong))
    room = maximum-covered
    require(0<=room<=maximum and wrong<=set(ranked),"review accounting")
    cutoff_tie = bool(0<budget<len(ranked) and
                      abs(probabilities[ranked[budget-1]]-.5)==abs(probabilities[ranked[budget]]-.5))
    return dict(brier=loss,errors=len(wrong),false_match=false_match,missed=len(wrong)-false_match,
                budget=budget,reviewed=len(reviewed),covered=covered,maximum=maximum,room=room,
                possible=100*room>=n,cutoff_tie=cutoff_tie,
                queue=digest(wire([rows[i]["q"] for i in reviewed])))


def block(rows, estimates):
    n = len(rows)
    if not n:
        return None
    freq = Counter(x["journal"] for x in rows)
    covered = sum(x["available"] for x in rows)
    recommended = sum(x["nonempty"] for x in rows)
    correct = sum(x["correct"] for x in rows)
    missing_empty = sum(not x["nonempty"] and not x["available"] for x in rows)
    present_empty = n-recommended-missing_empty
    methods = {k:classify(rows,[estimates[x["q"]][k] for x in rows]) for k in METHODS}
    return dict(size=n,journals=len(freq),largest=max(freq.values()),
                absent=n-covered,present=covered,present_correct=correct,
                present_wrong=covered-correct-present_empty,present_empty=present_empty,
                absent_proposed=n-covered-missing_empty,absent_empty=missing_empty,
                proposals=recommended,methods=methods)


def analyze(rows):
    require(rows and len({x["q"] for x in rows})==len(rows),"repeated query")
    require(all(x["year"] in (2019,2020,2021) and
                (not x["correct"] or x["available"] and x["nonempty"]) and
                x["nonempty"]==(x["features"] is not None) for x in rows),"target")
    yearly = {str(y):[x for x in rows if x["year"]==y] for y in (2019,2020,2021)}
    require(all(yearly.values()),"empty year")
    state = fit(yearly["2019"])
    prior = set()
    sections = {}
    bound = sha256()
    for year,queries in yearly.items():
        estimates = {x["q"]:predict(state,dict(nonempty=x["nonempty"],features=x["features"]))
                     for x in queries}
        bound.update(wire(estimates))
        journals = {x["journal"] for x in queries}
        sections[year] = dict(all=block(queries,estimates),
                              literal=block([x for x in queries if x["literal"]],estimates),
                              earlier_journals=len(journals & prior))
        prior.update(journals)
        if year=="2020":
            selected = min(METHODS,key=lambda k:sections[year]["all"]["methods"][k]["brier"])
    return dict(years=sections,selected=selected,source=digest(wire(rows)),predictions=bound.hexdigest(),
                review_possible=sections["2021"]["all"]["methods"][selected]["possible"])


def run():
    pairs = ceilings.cases()
    rows = build(pairs)
    require([x["q"] for x in rows]==[r["q"] for r in pairs],"query order")
    save(PRIVATE/"library.json",rows)
    report = dict(pairs=digest(wire(pairs)),**analyze(rows))
    save(BASE/"library.json",report)
    print("Selected",report["selected"],"review bound",report["review_possible"])
    for y,group in report["years"].items():
        sub = group["all"]
        print(y,sub["size"],sub["present"],sub["present_correct"],
              sub["methods"][report["selected"]]["room"])


if __name__=="__main__":
    run()
