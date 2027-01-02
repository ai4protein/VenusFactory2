"""Validate a numerical writer packet without opening a single preprint record."""
import json

from source import require, encoded, sha
import routing
from routing import between, vector, digest
import schedule as earlier


def calibration(body):
    require(type(body) is dict and set(body) == {"count", "changes", "initial"})
    n = between(body["count"], 60, 50000)
    between(body["changes"], 16, n-16)
    levels = body["initial"]
    require(type(levels) is list and len(levels) == 6)
    for row in levels:
        vector(row, 2, 0, n)
        require(row[0] <= row[1])
    require([sum(v) for v in zip(*levels, strict=True)] == [body["changes"], n])


def comparison(data, g, report):
    require(type(data) is dict and set(data) == {"scores", "first", "previous"})
    scores = data["scores"]
    n = report["count"]
    require(type(scores) is list and len(scores) == g-1)
    for row in scores:
        vector(row, 8, -2000000, 2000000)
        c, a, gain, projection, cost, full, muted, regret = row
        require(all(100 <= v <= 980100 for v in (c, a, full, muted)))
        require(0 <= cost <= 960400 and 0 <= regret <= full)
        require(abs(c-a-gain) <= 1 and abs(projection-cost-gain) <= 1)
    last = scores[-1]
    require(last[:2] == report["losses"][5:7])
    require((last[5], last[7]) == (report["common"]["loss"], report["common"]["regret"]))
    for key, version in (("first", 0), ("previous", max(0, g-3))):
        record = data[key]
        require(type(record) is dict and set(record) == {"errors", "moves"})
        errors, moves = record["errors"], record["moves"]
        require(type(errors) is list and len(errors) == 4)
        require(type(moves) is list and len(moves) == 9)
        for i, item in enumerate(moves):
            vector(item, 2, -980000, 980000)
            between(item[0], 0, n)
            require((i % 4 and item[0]) or item[1] == 0)
        for item in errors:
            vector(item, 3, -980000, 980000)
            vector(item[:2], 2, 0, n)
            require(sum(item[:2]) <= n)
        require([sum(x[0] for x in moves[j::3]) for j in range(3)] == report["common"]["counts"][:3])
        require(abs(scores[version][5]-last[5]-sum(x[1] for x in moves)) <= 6)
    if g <= 3:
        require(data["first"] == data["previous"])


def validate(text, opening, meta, g, arm, previous):
    require(type(text) is str and text.isascii() and 0 < len(text) <= 24000)
    require(opening and text.startswith(opening+"\n") and arm in routing.arms(g))
    raw = text[len(opening)+1:].encode("ascii")
    body = json.loads(raw)
    require(encoded(body) == raw)
    require(set(body) == {"generation", "reference", "fit", "proposals", "report", "history", "comparison"})
    require(between(body["generation"], 1, 5) == g and body["reference"] == routing.verify.ZERO)
    require(type(previous) is list and len(previous) == g-1 and body["proposals"] == previous)
    for draft in previous:
        if draft is not None:
            routing.verify.canonical(draft)
    calibration(body["fit"])
    require(type(meta) is dict and set(meta) == {"path", "replay", "locations", "history", "report", "comparison"})
    for name in ("path", "replay"):
        require((digest(meta[name]) == sha(encoded([]))) == (g == 1))
    for name in ("history", "report", "comparison"):
        require(meta[name] == sha(encoded(body[name])))
    report, locations, old = body["report"], meta["locations"], body["history"]
    if g == 1 or arm == "withheld":
        require(report is None and locations == old == [])
    else:
        n = between(report["count"], 40, 64)
        earlier.results(report, n)
        earlier.examples(report, locations, n)
        require(type(old) is list and len(old) == g-2)
        for row in old:
            earlier.results(row, between(row["count"], 40, 64), condensed=True)
    if arm in ("matched", "displaced"):
        comparison(body["comparison"], g, report)
    else:
        require(body["comparison"] is None)
    return sha(encoded(body["fit"]))
