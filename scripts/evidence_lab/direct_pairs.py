"""Deterministic, directed comparisons on ordered numerical ranking panels.

Only the two historical panels are read here. External callers supply an
already projected row and the historical plan to episodes(). No title or
test observation is used to assign a ranker pair or estimate its prior.
"""
from __future__ import annotations

from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SOURCES = {
    2025: ("docs/rsi/trial-learning/panel.json",
           "303a63fe36fe5ce722dd52c36c756e4b3fa19032fe4542d64becd9f06986e678"),
    2024: ("docs/rsi/generator-inheritance/panel.json",
           "97f0908f5b47dbc85914e1245aa74a677b8c39bd0cd18d7e5e9562812dc8121c"),
}
SALTS = dict(pairs="vf-direct-pairs-v1", split="vf-direct-split-v1", train="vf-direct-train-v1")
CHAINS = range(1, 7)
RANKERS = range(16)


def _digest(*fields):
    return sha256("|".join(map(str, fields)).encode("ascii")).digest()


def _row(row):
    if (type(row) is not dict or set(row) != {"topic", "reviews"}
            or type(row["topic"]) is not int or row["topic"] < 1
            or type(row["reviews"]) is not list or len(row["reviews"]) != 6):
        raise ValueError("Expected a numerical group with a positive ID and six queries")
    for review in row["reviews"]:
        if type(review) is not list or len(review) != 9:
            raise ValueError("Expected nine ordered pools")
        for pool in review:
            if (type(pool) is not list or len(pool) != 16
                    or any(type(x) is not int or not 0 <= x <= 10000 for x in pool)):
                raise ValueError("Expected 16 integer basis-point credits per pool")


def paired(year, row):
    """Return (incumbent, challenger, x, y, z) in query, triple and pair order."""
    if type(year) is not int or not 1000 <= year <= 9999:
        raise ValueError("Expected a four-digit integer year")
    _row(row)
    result = []
    for q, review in enumerate(row["reviews"]):
        for start in (0, 3, 6):
            order = sorted(RANKERS, key=lambda r: _digest(SALTS["pairs"], year, row["topic"], q, start, r))
            pools = review[start:start+3]
            for a, b in zip(order[::2], order[1::2], strict=True):
                x, y, z = (pool[b]-pool[a] for pool in pools)
                result.append((a, b, x, y, z))
    return result


def episodes(year, row, plan):
    """Attach a fixed prior to each directional comparison, retaining ties."""
    prior = plan.get("prior") if isinstance(plan, dict) else None
    if (type(prior) is not list or len(prior) != 16
            or any(type(v) is not list or len(v) != 16
                   or any(type(x) is not int or abs(x) > 10000 for x in v) for v in prior)
            or any(prior[i][j] != -prior[j][i] for i in RANKERS for j in RANKERS)):
        raise ValueError("Expected an antisymmetric 16 by 16 historical prior")
    return Counter((prior[a][b], x, y, z) for a, b, x, y, z in paired(year, row))


def _load():
    panels, sources = {}, {}
    for year, (path, expected) in SOURCES.items():
        raw = (ROOT/path).read_bytes().replace(b"\r\n", b"\n")
        digest = sha256(raw).hexdigest()
        if digest != expected:
            raise ValueError(f"Unexpected {year} historical panel digest")
        panel = json.loads(raw)
        meta = panel["meta"]
        if meta["topics"] != 89 or meta["reviews"] != 534:
            raise ValueError("Historical cohort shape")
        panels[year] = panel
        sources[str(year)] = dict(path=path, sha256=digest, **{k: meta[k] for k in (
            "source_sha256", "cohort_sha256", "assignment_sha256", "titles_sha256")})
    later, earlier = panels[2025]["meta"], panels[2024]["meta"]
    if (any(later[k] != earlier[k] for k in ("methods", "weights"))
            or any(earlier["prior_"+k] != later[k] for k in ("source_sha256", "cohort_sha256"))):
        raise ValueError("Inconsistent ranker order or cross-year exclusion provenance")
    return {y: p["rows"] for y, p in panels.items()}, sources


def _design(panels, sources):
    if set(panels) != set(SOURCES):
        raise ValueError("Only the two historical years may determine the prior")
    groups, splits = {}, {}
    totals = [0]*16
    denominator = 0
    for year in SOURCES:
        rows = panels[year]
        if not isinstance(rows, list) or len(rows) != 89:
            raise ValueError("Expected 89 groups per historical year")
        for i, row in enumerate(rows, 1):
            _row(row)
            if row["topic"] != i:
                raise ValueError("Unexpected historical topic order")
            groups[year, i] = row
        order = sorted(range(1, 90), key=lambda t: _digest(SALTS["split"], year, t))
        splits[str(year)] = dict(prior=order[:17], calibration=order[17:29], training=order[29:])
        for topic in order[:17]:
            for query in groups[year, topic]["reviews"]:
                for pool in query:
                    denominator += 1
                    for r, credit in enumerate(pool):
                        totals[r] += credit
    if denominator != 34*6*9:
        raise ValueError("Unexpected prior denominator")
    # Round the signed difference once, never the two component means.
    prior = [[round(Fraction(b-a, denominator)) for b in totals] for a in totals]
    plan = dict(sources=sources, salts=SALTS.copy(), splits=splits, prior=prior, totals=totals,
                denominator=denominator, batches={})
    calibration, training = Counter(), {}
    for year in SOURCES:
        split = splits[str(year)]
        for topic in split["calibration"]:
            calibration.update(episodes(year, groups[year, topic], plan))
        for topic in split["training"]:
            training[year, topic] = episodes(year, groups[year, topic], plan)
    batches = {}
    for c in CHAINS:
        batches[c] = [Counter() for _ in range(15)]
        ids = [{} for _ in range(15)]
        for year in SOURCES:
            order = sorted(splits[str(year)]["training"],
                           key=lambda t: _digest(SALTS["train"], year, c, t))
            for i, batch in enumerate(batches[c]):
                block = order[4*i:4*i+4]
                ids[i][str(year)] = block
                for topic in block:
                    batch.update(training[year, topic])
        plan["batches"][str(c)] = ids
    if calibration.total() != 24*144 or any(b.total() != 8*144 for seq in batches.values() for b in seq):
        raise ValueError("Incomplete calibration or development batches")
    return plan, batches, calibration


def design():
    """Return a JSON-compatible plan, six paths of counters and one calibration set."""
    return _design(*_load())
