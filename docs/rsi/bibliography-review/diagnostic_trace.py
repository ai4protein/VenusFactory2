"""Numeric replays of the diagnostic without seed lists or citation outcomes.

Each tested ranking maps to two integers per anonymous question -- its hit
count and a fifth-place tie indicator. No item position or score is exported.
"""
from dataclasses import dataclass,field

import checkpoints
import interpretation
import learning as l
from tally import digest, wire, need


def key(main,pairs):
    return digest(wire([list(main),pairs]))


@dataclass
class Trace:
    original: object
    seen: dict = field(default_factory=dict)

    @property
    def hit(self):
        return self.original.hit

    @property
    def solo(self):
        return self.original.solo

    def recommend(self,main,pairs):
        k = key(main,pairs)
        if k not in self.seen:
            self.seen[k] = list(self.original.recommend(main,pairs))
        return tuple(self.seen[k])


@dataclass
class Replay:
    hit: int
    solo: tuple
    tested: dict
    used: set = field(default_factory=set)

    def recommend(self,main,pairs):
        k = key(main,pairs)
        need(k in self.tested,"ranking unavailable")
        self.used.add(k)
        hits,tie = l.vector(self.tested[k],2,0,5)
        need(tie<=1,"tie code")
        return hits,tie


def record(panel,history):
    traced = [[Trace(q) for q in b] for b in panel]
    result = checkpoints.experiment(traced,history)
    table = [[dict(hit=q.hit,solo=list(q.solo),tested=q.seen) for q in b] for b in traced]
    return result,table


def replay(table,history,blocks,reference):
    need(type(table) is list and len(table)==len(blocks),"diagnostic size")
    panel = []
    for group,summary in zip(table,blocks,strict=True):
        need(type(group) is list and len(group)==summary["questions"],"block size")
        queries = []
        for q in group:
            need(type(q) is dict and set(q)=={"hit","solo","tested"} and
                 type(q["tested"]) is dict,"diagnostic fields")
            queries.append(Replay(l.bounded(q["hit"],0,5),l.vector(q["solo"],12,0,5),q["tested"]))
        need(sum(q.hit for q in queries)==summary["raw"][reference],"reference result")
        need([sum(q.solo[i] for q in queries) for i in range(12)]==summary["normalized"],"solo counts")
        panel.append(queries)
    result = checkpoints.experiment(panel,history)
    for group in panel:
        for q in group:
            need(q.used==set(q.tested),"unrecognized ranking")
    return result


def compare(report,table,history):
    result = replay(table,history,report["blocks"],report["reference"])
    need(digest(wire(result))==report["counterfactuals"],"diagnostic replay")
    for kind in ("submitted","installed"):
        need(wire(interpretation.analyze(result,kind))==wire(report[kind]),"diagnostic summary")
    return result
