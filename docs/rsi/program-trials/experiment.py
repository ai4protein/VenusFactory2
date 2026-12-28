"""Run program-level screening with conditional feedback and matched forks."""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import sys

import oracle

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[2]/"src"
sys.path.insert(0, str(SRC))
try:
    from agent.scientist.evidence_lab.active_screening import Program, BASE, COLUMNS
    from agent.scientist.evidence_lab.program_history import Batch, History, Event
    from agent.scientist.evidence_lab.program_value import exact
    from agent.scientist.evidence_lab.reading_editor import Pool, Rule
finally:
    sys.path.pop(0)

PANEL = "620294e5faa8fcd0e5a3f955ec514c08a7a0e3e8dbd7cfa0ba8ae3fa1eee1ffb"
BANK = "8276a02c2a6cf255e4c24ca1721d58d9f43ac7ac46048503b46d0305942d8a05"
ARMS = ("neither","generate","approve","both")
LIVE = (*ARMS,"disabled","hold","accept","rollback")
BLOCKS = 13


def need(ok):
    if not ok:
        raise ValueError("Program study invariant failed")


def pack(data):
    return json.dumps(data, sort_keys=True, separators=(",",":"), allow_nan=False).encode()


def digest(data):
    return sha256(data).hexdigest()


@lru_cache(maxsize=None)
def key(program):
    return digest(pack(program.export())) if program is not None else None


def load(name, pin):
    data = (HERE.parent/"selective-review"/name).read_bytes()
    need(digest(data) == pin)
    return json.loads(data)


def sources():
    # The previous file is public. Use its training support section alone.
    groups = load("transfer.json", PANEL)["support"]
    need(len(groups)==32 and all(len(g)==10 for g in groups))
    pools = [p for group in groups for p in group]
    blocks = [[pools[start+i:start+i+3] for i in range(0,24,3)]
              for start in range(0, 24*BLOCKS, 24)]
    need(len(pools) - len(blocks)*24 == 8)
    paths = [p for p in load("programs.json", BANK) if p["arm"]=="linked"]
    need([p["line"] for p in paths] == [0,1,2])
    need(all(p["status"] == ["valid"]*4 for p in paths))
    donors = [[Program(code) for code in p["programs"]] for p in paths]
    need(all(row[0]==Program(BASE) and len(set(row))==len(row)==5 for row in donors))
    return blocks, donors


def direct(blocks):
    def hits(rule, rows):
        pool = Pool(tuple(tuple(r[:6]) for r in rows))
        return sum(rows[i][-1] for i in rule.choose(pool))
    return [[[[hits(rule, pool) for pool in step] for step in group[1::2]]
             for group in blocks] for rule in (*COLUMNS,Rule((20,)*6))]


def versions(items):
    return [key(p) for p in items]


def values(batch):
    return [None if v is None else list(map(str, v)) for v in batch.values]


def advance(history, donor, score, *, line, kind, arm, prior=-1, shift=0, other=None):
    g = len(history.events)+1
    b = history.block
    trial = history.offer(donor, generate=arm in ("generate","both","disabled"),
                         approve=arm in ("approve","both","disabled"), reassigned=other)
    options = trial.programs
    candidate, fallback = trial.revision

    def observe(index):
        data = tuple(score(b,index,p) if p is not None else None for p in options)
        return Batch(b,index,options,data)

    pilot = observe(2*g-2)
    assign = {"assigned":1, "accept":1, "hold":0, "rollback":2}.get(arm)
    if assign is not None and options[assign] is None:
        need(kind != "spine")
        assign = 0
    decision = trial.decide(pilot, disable_return=arm=="disabled", assign=assign)
    action = decision.choice
    votes = decision.votes
    # No audit is requested until the assignment, vote and choice are fixed.
    audit = observe(2*g-1)
    final = decision.close(audit)
    event = final.events[-1]
    need(event.choice == action and final.stack[-1] == decision.selected)
    item = dict(b=b, l=line, g=g, kind=kind, arm=arm, prior=prior, shift=shift,
                stack=versions(history.stack), candidate=key(candidate), fallback=fallback,
                options=versions(options), pilot=values(pilot), audit=values(audit),
                vote=[None if x is None else str(x) for x in votes], choice=action,
                after=versions(final.stack), gap=str(event.gap), regret=str(event.regret))
    return final, item, candidate


def fork(spine, step, action):
    """At step 2 or 3 retain the same proposal but assign the index action."""
    before = spine.events[step-1]
    item = Event(before.pilot, before.audit, action)
    return History(spine.root, spine.block, spine.events[:step-1]+(item,))


def compute(blocks, donors, scorer):
    """Only completed, assigned histories can be donors for the rotation."""
    bank, records = {}, []

    def run(h, g, **kwargs):
        result, item, candidate = advance(h, g, scorer, **kwargs)
        records.append(item)
        bank[key(candidate)] = candidate.export()
        return result

    for line, path in enumerate(donors):
        base = path[0]
        bank[key(base)] = base.export()
        assigned = {}
        for b in range(len(blocks)):
            for arm in LIVE:
                live = History(base, b)
                for donor in path[1:]:
                    live = run(live, donor, line=line, kind="live", arm=arm)
            spine = History(base, b)
            for donor in path[1:4]:
                spine = run(spine, donor, line=line, kind="spine", arm="assigned")
            for step in (2,3):
                for action in range(3):
                    assigned[b, step, action] = fork(spine, step, action)

        for (b,step,prior), h in assigned.items():
            for arm in ARMS:
                for shift in range(len(blocks) if arm == "both" else 1):
                    other = None
                    if shift:
                        source = assigned[(b+shift)%len(blocks), step, prior]
                        other = source.events[-1]
                    run(h, path[step+1], line=line, kind="fork", arm=arm,
                        prior=prior, shift=shift, other=other)
    return bank, [versions(row) for row in donors], records


def study():
    import verify_paths

    blocks, donors = sources()

    @lru_cache(maxsize=None)
    def score(b, i, program):
        rows = blocks[b][i]
        expected = exact(program, rows)
        need(expected == oracle.exact(program.export(), rows))
        return expected

    bank, ids, rows = compute(blocks, donors, score)
    need(len(rows) == 5109)
    need(verify_paths.validate(bank, ids, rows))
    counts = score.cache_info()
    slots = sum(x is not None for r in rows for x in r["options"])
    need(counts.misses+counts.hits == slots*2)
    budget = dict(labelled_articles=24*8*BLOCKS, unused_articles=64,
                  programs=len(bank), triplets=counts.misses,
                  paths=counts.misses*784, cache_hits=counts.hits,
                  pilot_audit_slots=slots, nominal_positions=slots*12)
    return dict(bank=bank, donors=ids, direct=direct(blocks), budget=budget), rows
