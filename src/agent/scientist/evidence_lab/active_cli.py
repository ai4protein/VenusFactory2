"""Opt-in offline selective reading. Run with src on PYTHONPATH:

    python -B -m agent.scientist.evidence_lab.active_cli

One revision per process. Send one JSON object per line. First send:
{"type":"start","version":1,"plan":{"proposals":1,"checks":1},"seed":7,"budget":4}

Budget counts labels, exactly two per pool. Each phase has 1..64 pools.
Optional start fields: program (a bounded sample/edit/gate object, default
BASE) and state (copy the entire previous result.state to continue).
On each ready/next=pool, use its index and send a fresh pool, e.g.:
{"type":"pool","index":0,"ids":[0,1,2,3,4,5,6,7],"ranks":[[0,7,0,7,0,7],[1,6,1,6,1,6],[2,5,2,5,2,5],[3,4,3,4,3,4],[4,3,4,3,4,3],[5,2,5,2,5,2],[6,1,6,1,6,1],[7,0,7,0,7,0]]}

Each column ranks 0..7, best 7. Use stable anonymous local integer ids
(0..2**63-1), not article identifiers. The request gives two zero-based
positions, ticket weights, draw seed and exact marginal inclusion
probabilities pi (fraction strings in row order). Inspect only that pair.
Echo the exact index and pair with two bits in the same order. The example
above requests [3,5] at index 0. A synthetic reply is:
{"type":"labels","index":0,"pair":[3,5],"labels":[1,0]}

For a synthetic second pool use index 1, ids 8 through 15 and the same
rank pattern. With the example settings this requests [0,6]. Reply:
{"type":"labels","index":1,"pair":[0,6],"labels":[1,0]}

When ready/next=finish, send {"type":"finish"} and close stdin (EOF).
Only a successful run returns a result. The next index counts all pools
in this state chain. Reuse checks rely on honest, stable ids and unmodified
state. A handoff carries at most 32,768 local ids. There is no persistent
store. Include the program again to reuse a non-default one. This command
never installs a rule or calls a model.
"""
from __future__ import annotations

import json
import sys
from typing import TextIO

from .active_screening import BASE, Pool, Program, Rule, Session, Versions
from .offline_replay import _literal, _unique


# Bound the handoff as well as individual frames. At most 2,048 revisions
# of two pools fit this id limit, even if every revision pushes a new rule.
MAX_IDS = 32768
MAX_START = 1 << 20
MAX_MESSAGE = 4096


def _check(ok):
    if not ok:
        raise ValueError("Invalid selective reading message")


def _fields(obj, required, optional=()):
    _check(type(obj) is dict and set(required) <= obj.keys() <= set(required).union(optional))


def _number(token):
    # Validate the exact lexeme before conversion. Keep 1.0 distinct from
    # integer 1 in ranks, labels, indices and budget fields.
    return float(_literal(token))


def _message(source, kind, fields, optional=()):
    limit = MAX_START if kind == "start" else MAX_MESSAGE
    line = source.readline(limit+1)
    _check(type(line) is str and 0 < len(line) <= limit)
    value = json.loads(line, object_pairs_hook=_unique, parse_float=_number, parse_constant=_number)
    _fields(value, ("type", *fields), optional)
    _check(value["type"] == kind)
    return value


def _send(sink, **record):
    sink.write(json.dumps(record, separators=(",", ":"), allow_nan=False) + "\n")
    sink.flush()


def _ids(values):
    _check(type(values) is list and len(values) <= MAX_IDS)
    _check(all(type(i) is int and 0 <= i < 2**63 for i in values))
    _check(len(set(values)) == len(values))
    return set(values)


def _rule(values):
    _check(type(values) is list and len(values) == 6)
    return Rule(tuple(values))


def _restore(raw):
    _fields(raw, ("active", "earlier", "last", "seen"))
    seen = _ids(raw["seen"])
    _check(len(seen) % 8 == 0 and raw["seen"] == sorted(seen))
    _check(type(raw["earlier"]) is list and len(raw["earlier"]) <= len(seen)//16)
    active = _rule(raw["active"])
    earlier = tuple(_rule(x) for x in raw["earlier"])
    if raw["last"] is None:
        _check(not seen and not earlier)
        return Versions(active), seen

    _check(len(seen) >= 16)
    event = raw["last"]
    _fields(event, ("action", "base", "candidate"))
    action = event["action"]
    base = _rule(event["base"])
    candidate = _rule(event["candidate"])
    # Recreate the last transition, including the displaced version when a
    # rollback popped the stack. Reject impossible handoffs before sampling.
    before = earlier
    if action == "adopt":
        before = earlier[:-1]
    elif action == "revert":
        before = earlier+(active,)
    _check((len(before)+1)*16 <= len(seen))
    chain = before+(base,)
    _check(all(x not in chain[max(0,i-2):i] for i,x in enumerate(chain)))
    state = Versions(base,before).change(action,candidate)
    _check((state.active,state.earlier) == (active,earlier))
    return state, seen


def _export(state, seen):
    action, base, candidate = state.last
    return dict(active=state.active.weights, earlier=[r.weights for r in state.earlier],
                last=dict(action=action, base=base.weights, candidate=candidate.weights),
                seen=sorted(seen))


def _start(source):
    data = _message(source, "start", ("version","plan","seed","budget"), ("program","state"))
    _check(type(data["version"]) is int and data["version"] == 1)
    plan = data["plan"]
    _fields(plan, ("proposals","checks"))
    program = Program(data.get("program", BASE))
    state, seen = _restore(data["state"]) if "state" in data else (Versions(), set())
    session = Session(program, state, seed=data["seed"], **plan)
    pools = plan["proposals"] + plan["checks"]
    _check(type(data["budget"]) is int and data["budget"] == 2*pools)
    _check(len(seen) + 8*pools <= MAX_IDS)
    return session, seen, pools, plan["proposals"]


def _indexed(data, index):
    _check(type(data["index"]) is int and data["index"] == index)


def _pool(source, index, seen):
    data = _message(source, "pool", ("index","ids","ranks"))
    _indexed(data,index)
    ids = _ids(data["ids"])
    _check(len(ids) == 8 and ids.isdisjoint(seen))
    matrix = data["ranks"]
    _check(type(matrix) is list and len(matrix) == 8 and all(type(row) is list for row in matrix))
    pool = Pool(tuple(tuple(row) for row in matrix))
    seen.update(ids)
    return pool


def _labels(source, index, request):
    data = _message(source, "labels", ("index","pair","labels"))
    _indexed(data,index)
    pair = data["pair"]
    _check(type(pair) is list and all(type(i) is int for i in pair) and tuple(pair)==request.pair)
    _check(type(data["labels"]) is list and len(data["labels"]) == 2)
    return tuple(data["labels"])  # Reading verifies both are integer bits.


def _revision(source, sink):
    session, seen, limit, split = _start(source)
    start = len(seen)//8
    for offset in range(limit):
        index = start + offset
        phase = "proposal" if offset < split else "check"
        _send(sink, type="ready", next="pool", index=index, phase=phase, remaining=2*(limit-offset))
        request = session.request(_pool(source,index,seen))
        _send(sink, type="request", phase=request.phase, index=index, pair=request.pair,
              weights=request.weights, seed=request.seed, pi=[str(p) for p in request.pi])
        session.observe(request, _labels(source,index,request))

    _send(sink, type="ready", next="finish", remaining=0)
    _message(source, "finish", ())
    _check(source.read(1) == "")
    updated, scores = session.finish()
    gates = {name: None if not item["allowed"] else str(item["score"])
             for name,item in zip(("adopt","revert"),scores,strict=True)}
    _send(sink, type="result", version=1, used=2*limit, decision=updated.last[0],
          state=_export(updated,seen), scores=gates)


def run(source: TextIO, sink: TextIO) -> int:
    """Run a single transaction. Emit flushed JSONL only; errors are redacted."""
    try:
        _revision(source,sink)
    except (ValueError, TypeError, ArithmeticError, RecursionError):
        _send(sink, type="error", code="invalid_input")
        return 2
    return 0


def main() -> int:
    if sys.argv[1:] in (["--help"], ["-h"]):
        print(__doc__)
        return 0
    if sys.argv[1:]:
        _send(sys.stdout, type="error", code="unexpected_arguments")
        return 2
    return run(sys.stdin,sys.stdout)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, KeyboardInterrupt):
        raise SystemExit(1) from None
