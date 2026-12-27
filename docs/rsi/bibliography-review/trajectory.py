"""Replay the successful or failed deliveries before another panel can open."""
from tally import wire, digest, need, protect
from release import read, PANELS, BLIND, data
import writing as w
import episodes as e
import learning as l


def snapshot(vault,g):
    return vault/f"evaluation-{g}.json"


def require_wave(calls):
    need(len(calls["slots"])==(6 if calls["generation"]==1 else 24),"delivery coverage")
    for r in calls["slots"].values():
        need(not w.STOP.intersection(r["problems"]),"invalid wave")
        if r["program"] is not None:
            need(l.fingerprint(r["program"])==r["formula_digest"],"program integrity")


def accepted(vault,n):
    for i in range(1,n+1):
        need(read(vault/f"verified-{i}.json")==wire(dict(stamp=digest(read(vault/f"closed-{i}.json")))),
             "prior independent replay")


def advance(vault,previous,*,next_live=None):
    need(type(previous) is int and 0<=previous<=5 and
         (next_live is None or (type(next_live) is bool and previous<5)),"prior generation")
    if next_live is not None:
        accepted(vault,previous)
    states = e.new_states(w.ARMS)
    history = []
    chain = digest(wire([w.PLAN,w.TEXT,BLIND]))
    for i in range(1,previous+1):
        calls = w.conduct(vault,history,False)
        require_wave(calls)
        entry = read(snapshot(vault,i))
        stamp = data(vault/f"closed-{i}.json",None)
        need(stamp==dict(previous=chain,calls=digest(wire(calls)),evaluation=digest(entry)),
             "replay checkpoint")
        record = data(snapshot(vault,i),stamp["evaluation"])
        need(record["generation"]==i and record["panel"]==PANELS[i-1],"generation")
        states,rows,_ = e.step(states,w.submissions(calls),i,paths=record["paths"])
        need(wire(rows)==wire(record["decisions"]),"decision replay")
        history.append(rows)
        chain = digest(wire(stamp))
    calls = None
    if next_live is not None:
        calls = w.conduct(vault,history,next_live)
        require_wave(calls)
        chain = dict(previous=chain,calls=digest(wire(calls)))
    return states,history,chain,calls


def permissions(vault,g,*,diagnostic=False):
    need(type(g) is int and g in range(1,6) and (not diagnostic or g==5),"delivery phase")
    if diagnostic:
        accepted(vault,5)
        _,_,chain,_ = advance(vault,5)
        frozen = data(vault/"frozen.json",None)
        need(frozen==dict(protocol=w.PLAN,chain=chain,blind=BLIND),"frozen programs")
        return digest(wire(frozen))
    _,_,checkpoint,_ = advance(vault,g-1,next_live=False)
    return digest(wire(checkpoint))


def close(vault,checkpoint,record):
    g = record["generation"]
    protect(snapshot(vault,g),wire(record))
    stamp = dict(**checkpoint,evaluation=digest(wire(record)))
    protect(vault/f"closed-{g}.json",wire(stamp))
    if g==5:
        _,_,chain,_ = advance(vault,5)
        protect(vault/"frozen.json",wire(dict(protocol=w.PLAN,chain=chain,blind=BLIND)))
