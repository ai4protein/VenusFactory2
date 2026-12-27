"""Exercise Scientist's serialized reviewer on the original matched hit counts."""
from agent.scientist.evidence_lab.bibliography_review import (
    Strategy, PairedHits, BibliographyReviewer, Outcome, Vote, UNIT,
)

import episodes as e
import learning as l
import writing as w
from tally import wire, need


def method(p):
    return Strategy(l.fingerprint(p),l.policy(p))


def counts(path):
    r = len(path)//4
    need(1<=r<=5 and len(path)==4*r,"bundle size")
    hit = []
    for episode in path:
        action = episode["action"]
        hit.append(sum(episode["own"][i] if 1<=i<=action else episode["base"][i]
                       for i in range(4)))
    return [sum(hit[k:k+r]) for k in range(0,4*r,r)]


def run(series,row,paths,width,case):
    parent = series.incumbent
    need(parent.fingerprint==row["parent"],"input parent")
    proposed = None if row["program"] is None else method(row["program"])
    if proposed is None or parent==proposed:
        done = series.propose(case,row["parent"],proposed)
        need(isinstance(done,Outcome) and done.status==row["status"] and
             row["upper"] is None and done.installed==row["installed"],"unavailable offer")
        # Missing and duplicate submissions leave all four blocks with the
        # incumbent, even when the checkpoint analysis uses the initial rank.
        return sum(counts(paths[parent.fingerprint]))

    need(row["status"]=="offered","offer status")
    prior = counts(paths[parent.fingerprint])
    new = counts(paths[proposed.fingerprint])
    slots = len(paths[parent.fingerprint])*width*5
    stages = [PairedHits(slots,n,b) for n,b in zip(new,prior,strict=True)]
    action = series.propose(case,parent.fingerprint,proposed,stages[0])
    realized_hits = prior[0]
    for stage,measure in zip(("trial","monitor","follow_up"),stages[1:],strict=True):
        need(isinstance(action,Vote) and action.next_stage==stage,"next stage")
        need(action.assigned in (parent.fingerprint,proposed.fingerprint),"assignment")
        realized_hits += measure.proposed if action.assigned==proposed.fingerprint else measure.incumbent
        action = series.observe(case,stage,measure)
    need(isinstance(action,Outcome) and action.result is not None and
         action.installed==series.incumbent.fingerprint==row["installed"] and
         wire(e.details(action.result))==wire(row["upper"]),"independent decision")
    need((realized_hits-sum(prior))*100*UNIT==slots*action.result.realized,"actual slot accounting")
    return realized_hits


def verify(records):
    need(l.UNIT==UNIT,"policy scale")
    sessions = {(a,i):BibliographyReviewer(method(l.START)) for a in w.ARMS for i in w.LINES}
    totals = []
    for g,record in enumerate(records,1):
        need(record["generation"]==g,"out of order")
        need(set(record["decisions"])==set(w.ARMS) and
             all(len(rows)==len(w.LINES) for rows in record["decisions"].values()),"line coverage")
        if not record["blocks"]:
            need(not record["paths"] and all(row["status"]=="incomplete" and
                 row["upper"] is row["report"] is None and
                 row["parent"]==row["installed"]==sessions[a,i].incumbent.fingerprint
                 for a,rows in record["decisions"].items() for i,row in enumerate(rows)),"incomplete")
            totals.append(None)
            continue
        width = record["blocks"][0]["questions"]
        need(type(width) is int and 1<=width<=10 and
             all(type(b["questions"]) is int and b["questions"]==width for b in record["blocks"]),
             "mixed widths")
        need(record["paths"] and all(len(path)*4==len(record["blocks"])
             for path in record["paths"].values()),"unpaired stage budget")
        totals.append({a:[run(sessions[a,i],row,record["paths"],width,e.key("upper",g))
                          for i,row in enumerate(record["decisions"][a])] for a in w.ARMS})
    return totals
