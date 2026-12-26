"""Numerical sibling offers from archived, bounded literature ranking programs.

Each row is (sum on 40 context groups, A1, A2, B1, B2, C1, C2).
Each value is the offered minus incumbent credit in that panel's own
integer units. No external assessment file is opened by development().
"""
from functools import lru_cache
from hashlib import sha256
import json

import numpy as np

from agent.scientist.evidence_lab import lineage
from scripts.evidence_lab import operator_episodes as episodes


ROOT = episodes.ROOT / "docs/rsi"
BASE = ROOT / "lineage-study"
ARCHIVE = "ddf2c7d35706383ea4626c0fbb9b2719197ff594f60477a4bc37539b274405f7"
ARMS = ("adaptive", "blind", "fixed", "mixed")
SLOTS = tuple((p, arm) for p in range(1, 13) for arm in ARMS)
SCHEDULE = (2, 3, 4, 2, 3)
UNITS = {"development": 360000, "2021": 360000, "2020": 360000,
         "topics": 200000, "codes": 200000}


def _check(condition, message):
    if not condition:
        raise ValueError(message)


def _read(path, expected=None):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    if expected is not None:
        _check(sha256(raw).hexdigest() == expected, "Changed lineage archive")
    return json.loads(raw)


def _signature(rule):
    # An outer gate has no effect on a ranking replay.
    return tuple(tuple(rule[k]) for k in ("generate", "mass", "trial", "review"))


def _events(histories, g):
    _check(type(g) is int and 2 <= g <= 5, "Specify the archived generation, G2 through G5")
    for p, arm in SLOTS:
        history = histories[f"{p}-{arm}"]
        event = history[g-1]
        failed = event["proposal"] is None
        _check(len(history) == 5 and event["before"] == history[g-2]["retained"]
               and failed == bool(event["error"]) == (event["action"] == "failed"),
               "Inconsistent proposal history")
        yield event


def failures(g):
    """Mask in path-major, then adaptive/blind/fixed/mixed order for the archived generation."""
    events = _events(_read(BASE/"decisions.json", ARCHIVE)["histories"], g)
    return np.array([e["proposal"] is None for e in events], dtype=np.bool_)


def _prior(plan, count):
    _check(plan["denominator"] == count and len(plan["totals"]) == 16,
           "Unexpected prior population")
    return tuple(lineage.rounded(total, count) for total in plan["totals"])


def _score(rule, prior, group):
    search = lineage.Search(rule, prior)
    credit = 0
    for query in group:
        search.start_review()
        for i in range(0, len(query), 3):
            credit += search.observe(query[i], query[i+1], query[i+2])[-1]
    return credit


def _scores(prior, groups):
    """A short-lived cache confined to one panel and one prior."""
    cached = {}

    def vector(rule):
        key = _signature(lineage.validate(rule))
        if key not in cached:
            cached[key] = np.fromiter((_score(rule, prior, row) for row in groups),
                                      dtype=np.int64, count=len(groups))
        return cached[key]
    return vector


def _differences(events, vector, verify=None):
    columns = []
    for j, event in enumerate(events):
        parent = vector(event["before"])
        offered = parent if event["proposal"] is None else vector(event["proposal"])
        if verify is not None:
            verify(j, event, parent, offered)
        columns.append(offered-parent)
    _check(len(columns) == 48, "Incomplete offer bank")
    return np.stack(columns, axis=1)


def _pack(context, packet):
    """Combine 40 groups and n packets of six groups, preserving repeated slots."""
    _check(context.shape == (40, 48) and packet.shape[1:] == (6, 48)
           and context.dtype == packet.dtype == np.int64, "Packet shape or dtype")
    output = np.empty((len(packet), 48, 7), dtype=np.int64)
    output[:, :, 0] = context.sum(axis=0)
    output[:, :, 1:] = packet.transpose(0, 2, 1)
    return output


def _train_indices(plan, positions):
    paths = {}
    for p in range(1, 13):
        blocks = plan["batches"][str(p)]
        rows = [[positions[y, t] for y, ids in block.items() for t in ids] for block in blocks]
        _check(len(rows) == 15 and all(len(row) == 16 for row in rows)
               and {i for row in rows for i in row} == set(range(40, 280)), "Development overlap")
        paths[p] = np.asarray(rows, dtype=np.int64).reshape(5, 3, 16)
    return paths


@lru_cache(maxsize=1)
def _development():
    histories = _read(BASE/"decisions.json", ARCHIVE)["histories"]
    index = episodes._history()
    plan, _, _ = episodes.development()
    prior = _prior(plan, 68*6*9)
    order = [(y, t) for kind in ("adaptation", "training") for y in episodes.YEARS
             for t in plan["splits"][y][kind]]
    blocked = {(y, t) for y in episodes.YEARS for t in plan["splits"][y]["prior"]}
    _check(len(blocked) == 68 and len(order) == len(set(order)) == 280
           and blocked.isdisjoint(order), "Historical split changed")
    paths = _train_indices(plan, {key: i for i, key in enumerate(order)})
    score = _scores(prior, [index[y][t] for y, t in order])
    banks = {}
    for g in sorted(set(SCHEDULE)):
        def verify(j, event, parent, offered):
            # The archived proposal's own three batches must reproduce both levels.
            ids = paths[SLOTS[j][0]][g-1]
            for name, computed in (("before", parent), ("after", offered)):
                expected = [part[name] for part in event["scores"]]
                _check(np.array_equal(computed[ids], expected), "Archived development totals changed")
        banks[g] = _differences(_events(histories, g), score, verify)
    output = {}
    for p, path in paths.items():
        result = []
        for g, batches in zip(SCHEDULE, path, strict=True):
            values = banks[g]
            # A1,A2 from batch A, B1,B2 from B and C1,C2 from C at the same pair index.
            paired = batches.reshape(3, 8, 2).transpose(1, 0, 2).reshape(8, 6)
            result.append(_pack(values[:40], values[paired]))
        output[p] = result
    return output


def development():
    """Return fresh int64 arrays [8,48,7] at five generations on each of twelve paths."""
    return {p: [array.copy() for array in blocks] for p, blocks in _development().items()}


def _external(events, prior, groups, published=None):
    verify = None
    if published is not None:
        _check(published["unit"] == 4*UNITS["2021"] and published["groups"] == len(groups),
               "Original credit units or group count changed")

        def verify(j, event, parent, offered):
            p, arm = SLOTS[j]
            # Original files multiply each group total by four to represent a uniform mixture.
            before = published["credit"][arm][str(p)][3]
            after = published["offered"][arm][str(p)][4]
            _check(np.array_equal(4*parent, before) and np.array_equal(4*offered, after),
                   "Archived citation assessment totals changed")

    values = _differences(events, _scores(prior, groups), verify)
    end = 40 + ((len(groups)-40)//6)*6
    _check(end >= 46, "Insufficient external groups")
    return _pack(values[:40], values[40:end].reshape(-1, 6, 48))


@lru_cache(maxsize=1)
def _assessments():
    histories = _read(BASE/"decisions.json", ARCHIVE)["histories"]
    events = tuple(_events(histories, 5))
    plan, _, _ = episodes.development()
    prior = _prior(plan, 68*6*9)
    panels = _read(BASE/"panel.json")
    result = {}
    for year, count in (("2021", 82), ("2020", 75)):
        index = episodes._index(panels[year]["rows"], 6, 9)
        _check(len(index) == count, "Citation population changed")
        result[year] = _external(events, prior, list(index.values()), _read(BASE/f"{year}_rank.json"))

    for name, directory, count in (("topics", "feedback-operator", 316),
                                   ("codes", "feedback-operator/replication", 212)):
        rows = _read(ROOT/directory/"panel.json")["rows"]
        index = episodes._index(rows, 10, 3)
        spec, _, _ = episodes.external(rows)
        split = spec["splits"]
        # The two curation inventories have their own prior and method definitions.
        order = split["adaptation"][:40] + split["test"]
        _check(len(split["test"]) == count and len(set(order)) == 40+count
               and set(split["prior"]).isdisjoint(order), "External split changed")
        result[name] = _external(events, _prior(spec, 50*10*3), [index[t] for t in order])
    return result


def assessments():
    """Open the four assessment banks explicitly. No calls to this path occur in training."""
    return {k: v.copy() for k, v in _assessments().items()}
