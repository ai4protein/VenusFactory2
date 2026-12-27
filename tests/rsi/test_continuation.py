"""Counterfactual decision accounting on artificial fixed streams."""
from dataclasses import replace
from itertools import product
from math import lcm
from random import Random
from unittest import TestCase

from agent.scientist.evidence_lab.continuation import CalendarOffer, audit_path


def round_of(q,slots=5,/,**hits):
    return CalendarOffer(slots,q,tuple(hits.items()))


def choices(offers,weights):
    # Independent exhaustive forward search. Sum assignments window by
    # window and evaluate greediness only among plans for the same parent.
    def visit(n,p,total,myopic,path):
        if n==len(offers):
            yield total,myopic,path
            return
        row = offers[n]
        q = row.proposal
        methods = dict(row.measurements)
        outcomes = []
        for k in range(1 if q in (p,None) else 4):
            selected = [p]+[q]*k+[p]*(3-k)
            outcomes.append(sum(methods[j][i] for i,j in enumerate(selected))*weights[n])
        for k,value in enumerate(outcomes):
            yield from visit(n+1,q if k==3 else p,total+value,myopic and value==max(outcomes),path+(k,))
    return list(visit(0,"p",0,True,()))


class AttributionTests(TestCase):
    def test_continuation_reverses_retention_in_both_directions(self):
        for sign in (1,-1):
            flat = (2,)*4
            first = round_of("q",p=flat,q=(4,2,2,2-sign))
            last = round_of(None,p=flat,q=(2+sign,)*4)
            report = audit_path("p",(first,last),(2,0))
            r = report.timeline[0]
            self.assertEqual(r.continuation,sign*4)
            self.assertEqual((r.immediate[2],r.horizon[2]),(-sign,3*sign))
            self.assertEqual(r.local_costs[4],int(sign<0))
            self.assertEqual(r.path_costs[4],3*int(sign>0))
            self.assertEqual(report.best-report.myopic_high,3)
            self.assertEqual(report.timeline[1].reached,0)

    def test_unreached_losses_and_forced_stage(self):
        row = round_of("q",p=(5,2,3,0),q=(0,3,2,4))
        for count,cost in enumerate(((4,0,0,0,0,0),(0,0,3,0,0,0),
                                     (0,0,0,0,4,0),(0,)*6)):
            score = audit_path("p",(row,),(count,))
            r = score.timeline[0]
            self.assertEqual(r.reached,min(count+1,3))
            self.assertEqual(r.local_costs,cost)
            self.assertEqual(r.path_costs,cost)
            self.assertEqual(score.observed,10+(0,1,0,4)[count])

    def test_ties_may_change_the_parent_and_future_duplicate(self):
        flat = (1,)*4
        rows = (round_of("q",p=flat,q=flat),
                round_of("q",p=flat,q=(2,)*4))
        keep = audit_path("p",rows,(3,0))
        stay = audit_path("p",rows,(0,3))
        self.assertEqual(keep.timeline[1].reached,0)
        self.assertEqual(stay.timeline[1].reached,3)
        self.assertEqual((keep.myopic_low,keep.myopic_high,keep.best),(11,12,12))
        self.assertEqual(stay.timeline[0].local_costs,(0,)*6)
        self.assertEqual(stay.timeline[0].path_costs,(1,0,0,0,0,0))
        with self.assertRaises(ValueError):
            audit_path("p",rows,(3,1))

    def test_future_scores_with_no_parent_effect(self):
        rows = (round_of("q",p=(0,)*4,q=(0,1,0,1)),
                round_of("r",p=(2,)*4,q=(2,)*4,r=(1,)*4))
        for r in audit_path("p",rows,(1,2)).timeline:
            self.assertEqual(r.local_costs,r.path_costs)

    def test_all_paths_against_enumeration_with_budget_changes(self):
        rng = Random(745)
        for proposals in product(("q","r",None),repeat=3):
            active = {"p"}
            rows = []
            for q,n in zip(proposals,(2,3,5),strict=True):
                if q:
                    active.add(q)
                cells = {name:tuple(rng.randrange(n+1) for _ in range(4)) for name in sorted(active)}
                rows.append(round_of(q,n,**cells))
            for equal in (False,True):
                w = tuple(lcm(2,3,5)//r.slots if equal else 1 for r in rows)
                paths = choices(rows,w)
                best = max(x for x,_,_ in paths)
                greedy = [x for x,y,_ in paths if y]
                always = sum(sum(dict(row.measurements)["p"])*s for row,s in zip(rows,w,strict=True))
                parent = "p"
                advance = 0
                for row,s in zip(rows,w,strict=True):
                    hits = dict(row.measurements)
                    advance += hits[parent][0]*s
                    parent = row.proposal or parent
                    advance += sum(hits[parent][1:])*s
                for x,_,actions in paths:
                    report = audit_path("p",tuple(rows),actions,equal_rounds=equal)
                    self.assertEqual((report.observed,report.best,report.scale),(x,best,w))
                    self.assertEqual((report.stay,report.advance),(always,advance))
                    self.assertEqual((report.myopic_low,report.myopic_high),(min(greedy),max(greedy)))
                    self.assertEqual(sum(sum(v.path_costs) for v in report.timeline),best-x)
                    self.assertEqual(report.slots,360 if equal else 40)

    def test_common_offsets(self):
        def shifted(m):
            rows = tuple(round_of(q,6,p=(1+m,)*4,q=tuple(t+m for t in counts)) for
                         q,counts in (("q",(2,1,4,3)),("q",(0,2,4,3))))
            return audit_path("p",rows,(0,3))
        base,plus = shifted(0),shifted(2)
        for x,y in zip(base.timeline,plus.timeline,strict=True):
            self.assertEqual(replace(x,earned=x.earned+8),y)

    def test_fail_closed_on_incomplete_or_inconsistent_data(self):
        flat = (1,)*4
        base = round_of("q",p=flat,q=flat)
        for bad in ((),(("p",flat),),base.measurements*2,
                    (("q",(True,0,0,0)),),(("q",(1,2,3)),),(("q",(1,2,3,6)),)):
            with self.assertRaises(ValueError):
                replace(base,measurements=bad)
        for bad in (0,True,-1,2.5):
            with self.assertRaises(ValueError):
                replace(base,slots=bad)
        for inconsistent in (round_of("q",q=flat),round_of(None,p=flat,q=flat)):
            with self.assertRaises(ValueError):
                audit_path("p",(inconsistent,),(0,))
        for actions in ((),(False,),(-1,),(4,),(1,2)):
            with self.assertRaises(ValueError):
                audit_path("p",(base,),actions)
        with self.assertRaises(ValueError):
            audit_path("p",(round_of(None,p=flat),),(1,))
