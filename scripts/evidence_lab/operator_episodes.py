"""Frozen allocation of ordered numerical ranking comparisons.

development() reads only the four already exposed historical panels.
external(rows) is a pure projection of its supplied numeric rows, with a
separate prior, adaptation context and disjoint assessment groups.
"""
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SOURCES = {
    "docs/rsi/direct-review/panel.json": "0c54d9da0a31c73e00ed3ef937cc8ee2fdbbe3b51dd455bb67fd3f77897ef05a",
    "docs/rsi/generator-inheritance/panel.json": "97f0908f5b47dbc85914e1245aa74a677b8c39bd0cd18d7e5e9562812dc8121c",
    "docs/rsi/trial-learning/panel.json": "303a63fe36fe5ce722dd52c36c756e4b3fa19032fe4542d64becd9f06986e678",
}
YEARS = {"2022": 87, "2023": 90, "2024": 89, "2025": 89}
SALTS = {k: f"vf-operator-{k}-v1" for k in ("split", "train", "pairs")}
CHAINS = range(1, 13)
RANKERS = range(16)


def _digest(name, *fields):
    message = "|".join([SALTS[name], *map(str, fields)])
    return sha256(message.encode("ascii")).digest()


def _index(rows, queries, pools):
    if type(rows) is not list:
        raise ValueError("Expected a list of numerical groups")
    index = {}
    for topic, row in enumerate(rows, 1):
        if (type(row) is not dict or set(row) != {"topic", "reviews"}
                or type(row["topic"]) is not int or row["topic"] != topic
                or type(row["reviews"]) is not list or len(row["reviews"]) != queries):
            raise ValueError("Expected consecutive group IDs and the prescribed query count")
        for review in row["reviews"]:
            if type(review) is not list or len(review) != pools:
                raise ValueError("Unexpected number of ordered pools")
            for pool in review:
                if (type(pool) is not list or len(pool) != 16
                        or any(type(v) is not int or not 0 <= v <= 10000 for v in pool)):
                    raise ValueError("Expected 16 integer scores in basis points")
        index[topic] = row["reviews"]
    return index


def _prior(groups):
    totals = [0]*16
    denominator = 0
    for reviews in groups:
        for review in reviews:
            for pool in review:
                denominator += 1
                for i, value in enumerate(pool):
                    totals[i] += value
    # Subtract totals before rounding the signed difference once, ties to even.
    prior = [[round(Fraction(b-a, denominator)) for b in totals] for a in totals]
    return dict(denominator=denominator, totals=totals, prior=prior)


def _episodes(year, topic, rows, prior):
    """Visit queries, consecutive triples, then consecutive directed ranker pairs."""
    output = []
    for q, review in enumerate(rows[topic]):
        for start in range(0, len(review), 3):
            order = sorted(RANKERS, key=lambda r: _digest("pairs", year, topic, q, start, r))
            x, y, z = review[start:start+3]
            for a, b in zip(order[::2], order[1::2], strict=True):
                output.append((prior[a][b], x[b]-x[a], y[b]-y[a], z[b]-z[a]))
    return output


def _history():
    panels = {}
    for name, expected in SOURCES.items():
        raw = (ROOT/name).read_bytes().replace(b"\r\n", b"\n")
        if sha256(raw).hexdigest() != expected:
            raise ValueError("Changed historical panel: "+name)
        panel = json.loads(raw)
        if name == "docs/rsi/direct-review/panel.json":
            panels.update(panel)
        else:
            year = "2024" if name == "docs/rsi/generator-inheritance/panel.json" else "2025"
            panels[year] = panel
    if set(panels) != set(YEARS):
        raise ValueError("Historical years changed")
    index = {}
    for year, count in YEARS.items():
        meta = panels[year]["meta"]
        if (len(panels[year]["rows"]) != count or meta["topics"] != count
                or meta["reviews"] != 6*count or any(meta[k] != panels["2025"]["meta"][k]
                                                     for k in ("methods", "weights"))):
            raise ValueError("Historical group count or method mapping changed")
        index[year] = _index(panels[year]["rows"], 6, 9)
    return index


def development():
    """Return a JSON plan, 5,760 ordered adaptation examples and 12 paths of 15 blocks.

    The year order inside every block and the context is 2022 through 2025.
    Blocks 3g, 3g+1 and 3g+2 are A, B, C of zero-based generation g.
    """
    index = _history()
    splits = {}
    for year in YEARS:
        order = sorted(index[year], key=lambda t: _digest("split", year, t))
        splits[year] = dict(prior=order[:17], adaptation=order[17:27], training=order[27:87],
                            unused=order[87:])
    plan = dict(salts=SALTS.copy(), sources=SOURCES.copy(), splits=splits, batches={},
                **_prior(index[y][t] for y in YEARS for t in splits[y]["prior"]))
    adaptation, training = [], {}
    for year in YEARS:
        for topic in splits[year]["adaptation"]:
            adaptation.extend(_episodes(year, topic, index[year], plan["prior"]))
        for topic in splits[year]["training"]:
            training[year, topic] = _episodes(year, topic, index[year], plan["prior"])
    blocks = {}
    for chain in CHAINS:
        order = {year: sorted(splits[year]["training"], key=lambda t: _digest("train", year, chain, t))
                 for year in YEARS}
        allocation = plan["batches"][str(chain)] = [
            {year: order[year][i:i+4] for year in YEARS} for i in range(0, 60, 4)]
        blocks[chain] = [[episode for year in YEARS for topic in batch[year]
                          for episode in training[year, topic]] for batch in allocation]
    if (plan["denominator"] != 68*6*9 or len(adaptation) != 40*144
            or any(len(v) != 16*144 for path in blocks.values() for v in path)):
        raise ValueError("Incomplete historical allocation")
    return plan, adaptation, blocks


def external(rows):
    """Return a new prior plan, 4,000 context examples and at least 200 groups of 80.

    No files are consulted. The literal 'external' replaces year in the two
    relevant salts. Every test group keeps its position in the original split order.
    """
    index = _index(rows, 10, 3)
    if len(index) < 300:
        raise ValueError("Need 50 prior, 50 adaptation and at least 200 test groups")
    order = sorted(index, key=lambda t: _digest("split", "external", t))
    split = dict(prior=order[:50], adaptation=order[50:100], test=order[100:])
    plan = dict(salts={k: SALTS[k] for k in ("split", "pairs")}, year="external", splits=split,
                **_prior(index[t] for t in split["prior"]))
    adaptation = [episode for t in split["adaptation"]
                  for episode in _episodes("external", t, index, plan["prior"])]
    groups = [_episodes("external", t, index, plan["prior"]) for t in split["test"]]
    if plan["denominator"] != 1500 or len(adaptation) != 4000 or any(len(g) != 80 for g in groups):
        raise ValueError("Incomplete external allocation")
    return plan, adaptation, groups
