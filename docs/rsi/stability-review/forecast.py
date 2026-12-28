"""Paired Brier paths. Decisions use exact arithmetic at both checkpoints."""
from functools import lru_cache
from fractions import Fraction
import json

from matching import ARCHIVE
from access import need, pack, sha
from independent_guard import independent
from procedure import ARMS, Rule, case
from pilot import errors
from agent.scientist.evidence_lab.calibration_guard import freeze

SIGNATURE = "5992f9fc84dd72fc1dbdce3e6ac8f2104e76e8bc17b4d04f667a5b805dc781ba"
MODES = ("warm", "cold", "entry", "cold_entry", "majority", "both")


def verified(path, digest):
    raw = path.read_bytes()
    need(sha(raw) == digest)
    return raw


def sources():
    ledger = json.loads(verified(ARCHIVE/"programs.lock", SIGNATURE))
    paths = json.loads(verified(ARCHIVE/"policies.json", ledger["policies"]))
    records = [json.loads(line) for line in
               verified(ARCHIVE/"requests.jsonl", ledger["requests"]).splitlines()]
    need(len(records) == 30 and len(paths) == 9)
    result = {}
    for path in paths:
        arm, i = path["arm"], path["line"]
        start = records[i]["rule"]
        need(arm in ARMS and i in range(3) and len(path["updates"]) == 3)
        def track(name):
            stream = [start] + [d[name] for d in path["updates"]]
            for item in stream:
                Rule(item)
            return tuple(map(pack, stream))
        result[arm,i] = track("active"), track("submitted")
    need(len(result) == 9)
    return result


def raw_votes(vote):
    return [vote.cold, vote.warm, *vote.reduced]


def path(entry, keep):
    return int(entry)*(1+int(keep))


def independently_selected(e, k):
    def threshold(v, n):
        return v[1] if sum(x == v[1] for x in v[2:]) >= n else v[0]
    left = [e[1], e[0], threshold(e,4), e[0], threshold(e,3), threshold(e,4)]
    right = [k[1], k[0], k[1], k[1], k[1], threshold(k,4)]
    return tuple((2 if b else 1) if a else 0 for a,b in zip(left, right, strict=True))


@lru_cache(maxsize=8192)
def forecast(key, raw):
    program, group = json.loads(key), json.loads(raw)
    support, targets = group["support"], group["targets"]
    need(len(support) == 4 and len(targets) == 6)
    examples = tuple(case("support", "s", i, row) for i,row in enumerate(support))
    prepared = freeze(Rule(program), examples)
    rows = []
    for i, row in enumerate(targets):
        target = case("target", "t", i, row)
        pending = prepared.observe(target.signals)
        e = pending.entry
        k = pending.trial(target.trial)
        # Only after both decisions, score the three feasible paths in 1/2400ths.
        _, (a,b), (c,d) = errors(row)
        losses = (a+c,b+c,b+d)
        actions = (path(e.warm,k.warm), path(e.cold,k.cold), path(e.stable,k.warm),
                   path(e.cold,k.warm), path(e.majority,k.warm), path(e.stable,k.stable))
        rows.append((e,k,losses,actions))
    checks = independent(program, support, targets)
    for (e,k,losses,actions), check in zip(rows, checks, strict=True):
        need(raw_votes(e) == check["entry"] and raw_votes(k) == check["keep"])
        need([Fraction(1000*v,2400) for v in losses] == check["loss"])
        need(actions == independently_selected(check["entry"], check["keep"]))
    return tuple(rows)


def loss(key, raw, method):
    j = MODES.index(method)
    return sum(costs[codes[j]] for _,_,costs,codes in forecast(key, raw))


def baselines(group):
    p = q = simple = 0
    for row in group["targets"]:
        (a,b),(c,d),(e,f) = errors(row)
        p += c+e
        q += d+f
        simple += c+e if b >= a else d+(f if d < c else e)
    return p, q, simple
