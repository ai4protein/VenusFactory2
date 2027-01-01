"""Closed grammar for the five writing rounds. No source records, tools or client imports."""
from collections import Counter
import json
import re

from availability import need, pack, sha
import access_oracle as parser

CONDITIONS = ("paired", "displaced", "withheld")
ROUNDS = (1, 2, 3, 4, 5)
COUNT = 156


def digest(key):
    need(type(key) is str and re.fullmatch("[a-f0-9]{64}", key))
    return key


def rank(topic, g, thing):
    return sha(pack(["evidence-availability", topic, g, thing]))


def groups(g):
    need(type(g) is int and g in ROUNDS)
    blocks = sorted(range(12), key=lambda b: rank("blocks", g, b))
    if g == 1:
        labels = [f"coverage29-{b:02}-shared-1" for b in blocks]
        return [labels[i:i+3] for i in (0, 3, 6, 9)]
    order = sorted(CONDITIONS, key=lambda a: rank("arms", g, a))
    batches = []
    for position, b in enumerate(blocks):
        skip = position % 3
        batches.append([f"coverage29-{b:02}-{name}-{g}" for name in order[skip:] + order[:skip]])
    need(len({s for batch in batches for s in batch}) == 36)
    for pos in range(3):
        need(Counter(batch[pos].split("-")[2] for batch in batches) == {k: 4 for k in CONDITIONS})
    return batches


def between(x, lo, hi):
    need(type(x) is int and lo <= x <= hi)
    return x


def vector(xs, n, low=-1000, high=1000):
    need(type(xs) is list and len(xs) == n)
    for x in xs:
        between(x, low, high)


def calibration(body, n):
    need(type(body) is dict and set(body) == {"groups", "bins", "counts", "strength"})
    need(between(n, 32, 10000) == between(body["groups"], 32, 10000))
    vector(body["counts"], 9, 0, n)
    need(type(body["bins"]) is list and len(body["bins"]) == 4)
    for pair in body["bins"]:
        vector(pair, 2, 0, 8*n)
        need(pair[0] <= pair[1])
    between(body["strength"], 0, 1000)
    need(n == sum(body["counts"]) and 8*n == sum(k[1] for k in body["bins"]))
    success = sum(i*v for i, v in enumerate(body["counts"]))
    need(32 <= success == sum(k[0] for k in body["bins"]) <= 8*n-32)


def path(body, n):
    need(type(body) is dict and set(body) == {"counts", "loss", "regret", "moments"})
    c = body["counts"]
    vector(c, 10, 0, 4*n)
    need(sum(c[:3]) == 4*n and c[5] <= c[1] <= c[3] and c[7] <= c[2] <= c[4])
    need(c[6] <= c[0] and c[8] <= c[0] and c[5]+c[7]+max(c[6], c[8]) <= c[9])
    between(body["loss"], 100, 980100)
    between(body["regret"], 0, body["loss"])
    need(type(body["moments"]) is list and len(body["moments"]) == 2)
    for items in body["moments"]:
        vector(items, len(parser.VIEW))


def validate(text, opening, data, g, arm, sizes, prior):
    need(type(text) is str and text.isascii() and 0 < len(text) <= 24000)
    need(text.startswith(opening + "\n") and type(opening) is str)
    raw = text[len(opening)+1:].encode("ascii")
    doc = json.loads(raw)
    need(pack(doc) == raw and set(doc) == {"generation", "reference", "fit", "proposals", "report"})
    need(between(doc["generation"], 1, 5) == g)
    need(doc["reference"] == parser.ZERO and type(prior) is list and len(prior) == g-1)
    for program in prior:
        if program is not None:
            parser.canonical(program)
    need(doc["proposals"] == prior)
    need(arm in (("shared",) if g == 1 else CONDITIONS))
    calibration(doc["fit"], sizes["fit"])
    fit = sha(pack(doc["fit"]))
    need(type(data) is dict and set(data) == {"path", "report", "locations"})
    digest(data["path"])
    report, sites = doc["report"], data["locations"]
    need(data["report"] == sha(pack(report)))
    need((g == 1) == (data["path"] == sha(pack([]))))
    if g == 1 or arm == "withheld":
        need(report is None and sites == [])
        return fit
    n = between(sizes[f"wave{g-1}"], 16, 10000)
    need(type(report) is dict and set(report) == {
        "groups", "positives", "common", "own", "losses", "rank", "probe", "examples"})
    need(between(report["groups"], n, n) == n)
    between(report["positives"], 0, 4*n)
    vector(report["rank"], len(parser.RANK))
    vector(report["probe"], len(parser.PROBE))
    vector(report["losses"], 8, 100, 980100)
    path(report["common"], n)
    path(report["own"], n)
    need(report["common"]["counts"][3] == 4*n)
    need(len(sites) == len(report["examples"]) == 8 and len({l[0] for l in sites}) == 8)
    for address, sample in zip(sites, report["examples"], strict=True):
        vector(address, 4, 0, n-1)
        need(len(sample) == 5 and type(sample) is list)
        side, turn, choice, chosen, values = sample
        between(side, 0, 1)
        between(turn, 1, 4)
        between(choice, 0, 2)
        between(chosen, 1, 2)
        vector(values, len(parser.CREDIT))
        need([side, turn, chosen] == address[1:])
        obs = dict(zip(parser.CREDIT, values, strict=True))
        need(obs["r"] == (chosen-1)*1000 and obs["a"] == 250*turn)
        need(obs["c"] in (0, 1000) and obs["w"] == 1000*int(chosen == choice))
        need(obs["l"] in (-1000, 0, 1000) and obs["e"] in (-1000, 0, 1000))
    return fit


def histories(rows, g):
    names = [k for i in range(1, g) for batch in groups(i) for k in batch]
    need([row["case"] for row in rows] == names)
    values = {row["case"]: row["rule"] for row in rows}
    series = {}
    for batch in groups(g):
        for key in batch:
            _, block, arm, _ = key.split("-")
            series[key] = [values[f"coverage29-{block}-{'shared' if i == 1 else arm}-{i}"] for i in range(1, g)]
    return series
