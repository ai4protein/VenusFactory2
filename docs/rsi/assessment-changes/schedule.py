"""Balanced request positions, shared histories and a numerical packet grammar."""
from collections import Counter
import json

import editions as e
from editions import need, pack, sha
import access_oracle as verify
from access_schema import digest, vector, between

ARMS = ("paired", "displaced", "withheld")
ORDER = (*ARMS, "swapped")
BLOCKS = 12
ROUNDS = (1, 2, 3, 4, 5)
COUNT = 180
SAMPLES = 8


def arms(g):
    need(type(g) is int and g in ROUNDS)
    if g == 1:
        return ("shared",)
    return ARMS if g <= 3 else ORDER


def role(arm, g):
    need(arm in arms(g) and g > 1)
    return "wave" + str(8-g if arm == "swapped" else g-1)


def label(b, arm, g):
    need(e.integer(b, 0, BLOCKS-1) and arm in arms(g))
    return f"edition33-{b:02}-{arm}-{g}"


def parent(arm, earlier):
    if earlier == 1:
        return "shared"
    if earlier < 4 and arm == "swapped":
        return "paired"
    return arm


def predecessors(b, arm, g):
    need(arm in arms(g))
    return [label(b, parent(arm,i), i) for i in range(1,g)]


def groups(g):
    """The two order conditions run together, balanced over the three launch positions."""
    conditions = arms(g)
    blocks = sorted(range(BLOCKS), key=lambda b:e.key("order",g,b))
    batches = []
    if g == 1:
        start = [label(b,"shared",1) for b in blocks]
        batches = [start[t:t+3] for t in range(0,BLOCKS,3)]
    elif g <= 3:
        names = sorted(conditions, key=lambda s:e.key("arms",g,s))
        for i,b in enumerate(blocks):
            k = i%3
            batches.append([label(b,arm,g) for arm in names[k:] + names[:k]])
    else:
        for offset in range(0, BLOCKS, 3):
            triple = blocks[offset:offset+3]
            p = (g + offset//3)%2
            side, later = (("displaced","withheld") if p else ("withheld","displaced"))
            names = sorted(("paired","swapped",side), key=lambda s:e.key("slot",g,offset,s))
            rows = [[label(b,arm,g) for arm in names[j:]+names[:j]] for j,b in enumerate(triple)]
            rows.append([label(b,later,g) for b in triple])
            batches.extend(sorted(rows, key=lambda jobs:e.key("batch",g,jobs)))
    expected = {label(b,a,g) for a in conditions for b in blocks}
    need(len(expected) == len(batches)*3 and {x for row in batches for x in row} == expected)
    for column in zip(*batches, strict=True):
        need(Counter(k.split("-")[2] for k in column) == {a:4 for a in conditions})
    return batches


def histories(rows, g):
    names = [v for i in range(1,g) for row in groups(i) for v in row]
    need([r["case"] for r in rows] == names)
    bank = {r["case"]:r["rule"] for r in rows}
    return {label(b,arm,g): [bank[v] for v in predecessors(b,arm,g)]
            for b in range(BLOCKS) for arm in arms(g)}


def calibration(data):
    need(type(data) is dict and set(data) == {"count","changes","initial"})
    need(between(data["count"],82,82) == 82)
    between(data["changes"],16,66)
    levels = data["initial"]
    need(type(levels) is list and len(levels) == 6)
    for pair in levels:
        vector(pair,2,0,82)
        need(pair[0] <= pair[1])
    need(sum(v[0] for v in levels) == data["changes"] and sum(v[1] for v in levels) == 82)


def results(report, n, *, condensed=False):
    fields = {"count","positives","losses","common","own"}
    if not condensed:
        fields.update(("examples","rank","probe"))
    need(type(report) is dict and set(report) == fields)
    between(report["count"],n,n)
    between(report["positives"],0,n)
    vector(report["losses"],12,100,980100)
    for name in ("common","own"):
        row = report[name]
        required = ("loss","regret","counts") if condensed else ("loss","regret","counts","moments")
        need(type(row) is dict and set(row) == set(required))
        between(row["loss"],100,980100)
        between(row["regret"],0,row["loss"])
        c = row["counts"]
        vector(c,10,0,n)
        need(sum(c[:3]) == n and c[5] <= c[1] <= c[3] and c[7] <= c[2] <= c[4])
        need(c[6] <= c[0] and c[8] <= c[0] and c[5]+c[7]+max(c[6], c[8]) <= c[9])
        need(name != "common" or c[3] == n)
        if not condensed:
            need(type(row["moments"]) is list and len(row["moments"]) == 2)
            for k in row["moments"]:
                vector(k,len(verify.VIEW))
    need(report["losses"][7] == report["own"]["loss"])


def examples(report, locations, n):
    vector(report["rank"],len(verify.RANK))
    vector(report["probe"],len(verify.PROBE))
    samples = report["examples"]
    need(type(locations) is list and type(samples) is list and len(locations) == len(samples) == SAMPLES)
    for address,sample in zip(locations,samples,strict=True):
        vector(address,3,0,n-1)
        need(type(sample) is list and len(sample) == 4)
        side, chosen, alt, values = sample
        between(side,0,1)
        between(chosen,0,2)
        between(alt,1,2)
        need([side,alt] == address[1:])
        vector(values,len(verify.CREDIT))
        facts = dict(zip(verify.CREDIT,values,strict=True))
        need(facts["a"] == 1000 and facts["w"] == 1000*int(chosen == alt))
        need(facts["r"] == 1000*(alt-1) and facts["c"] in (0,1000))
        need(facts["l"] in (-1000,0,1000) and facts["e"] in (-1000,0,1000))
    need(len({row[0] for row in locations}) == SAMPLES)


def validate(text, opening, details, g, arm, previous):
    need(type(text) is str and text.isascii() and 0 < len(text) <= 24000)
    need(opening and text.startswith(opening+"\n") and arm in arms(g))
    raw = text[len(opening)+1:].encode("ascii")
    body = json.loads(raw)
    need(pack(body) == raw and set(body) == {"generation","reference","fit","proposals","report","history"})
    need(between(body["generation"],1,5) == g and body["reference"] == verify.ZERO)
    need(type(previous) is list and len(previous) == g-1 and body["proposals"] == previous)
    for p in previous:
        if p is not None:
            verify.canonical(p)
    calibration(body["fit"])
    need(type(details) is dict and set(details) == {"path","report","locations","history"})
    digest(details["path"])
    need((details["path"] == sha(pack([]))) == (g == 1))
    report, sites, old = body["report"], details["locations"], body["history"]
    need(details["report"] == sha(pack(report)) and details["history"] == sha(pack(old)))
    if g == 1 or arm == "withheld":
        need(report is None and sites == old == [])
    else:
        sizes = dict(zip(e.QUEUE,e.SIZES,strict=True))
        n = sizes[role(arm,g)]
        results(report,n)
        examples(report,sites,n)
        need(type(old) is list and len(old) == g-2)
        for j,row in enumerate(old,2):
            results(row,sizes[role(parent(arm,j),j)],condensed=True)
    return sha(pack(body["fit"]))
