"""No network, author, notebook or service access."""
from dataclasses import FrozenInstanceError
from fractions import Fraction as Q
from itertools import product
import unittest

from agent.scientist.evidence_lab.offline_replay import Rule, State
from agent.scientist.evidence_lab.paired_review import (
    ADMISSION, BOTH, RETENTION, UNCHANGED, Batch, Choice, Matched, Observation,
    Supervisor, adjudicate, combine, matched_batch,
)


def rule(e, k):
    return Rule({"entry": e, "keep": k})


def row(label, b, c):
    return Observation(label, (Q(1),Q(0)), Q(b), Q(c))


def score(current, proposed, *values):
    items = tuple(row(str(i), *pair) for i,pair in enumerate(values))
    return adjudicate((matched_batch(current, proposed, items, closed=0),), before=1)


class Paired(unittest.TestCase):
    def test_each_hybrid_equals_native_replay(self):
        for a,k,z,t,b,c in product((0,1),(0,1),(-1,1),(-1,1),(-1,0,1),(-1,0,1)):
            old = rule(a,k)
            new = rule(z,t)
            result = score(old,new,(b,c))
            for rec in result.alternatives:
                policy = combine(old,new,rec.change)
                trial = State(policy).begin(((Q(1),Q(0)),)).trial((Q(b),))
                item = trial.finish((Q(c),)).history[0]
                self.assertEqual(rec.payoff,(item.gain,))
                self.assertEqual(rec.forced,(item.c * trial.forced[0],))

    def test_keep_is_not_positive_restore(self):
        b = matched_batch(rule(0,0),rule(1,1),(row("a",1,-1),),closed=4)
        self.assertFalse(b.cases[0].current.keep)
        self.assertEqual(adjudicate((b,),before=5).selected,ADMISSION)
        self.assertEqual(score(rule(1,0),rule(0,1),(1,1)).selected,RETENTION)
        self.assertEqual(score(rule(0,0),rule(1,1),(1,1)).selected,BOTH)
        self.assertEqual(score(rule(1,1),rule(0,0),(1,1)).selected,UNCHANGED)

    def test_common_support_veto(self):
        # Only the first case is reached. New retention helps there but harms
        # two other opportunities on the forced path.
        rows=tuple(Matched(str(i),Choice(i==0,False),Choice(i==0,True),Q(0),Q(c))
                   for i,c in enumerate((1,-1,-1)))
        paired=adjudicate((Batch(1,rows),),before=2)
        self.assertGreater(paired.alternatives[1].payoff[0],0)
        self.assertLess(paired.alternatives[1].forced[0],0)
        self.assertEqual(paired.selected,UNCHANGED)

    def test_history_and_exact_tie(self):
        def block(i,value):
            return Batch(i,(Matched(str(i),UNCHANGED,ADMISSION,Q(value),Q(1)),))
        for values in ((1,0,-1),(-1,-1,1),(1,Q(-1,4))):
            history=tuple(block(i,x) for i,x in enumerate(values))
            self.assertEqual(adjudicate(history,before=9).selected,UNCHANGED)
        self.assertEqual(adjudicate((block(1,1),block(2,0)),before=3).selected,ADMISSION)
        self.assertEqual(adjudicate((),before=1).selected,UNCHANGED)
        self.assertEqual(score(rule(0,0),rule(1,1),(1,0)).selected,ADMISSION)

    def test_delayed_visibility(self):
        a,b=rule("u","u"),rule(["sub",1,"u"],"avg")
        votes=[]
        for v in (0,1,-1):
            case=matched_batch(a,b,(row("z",1,v),),closed=4).cases[0]
            votes.append((case.current,case.proposed))
        self.assertEqual(len(set(votes)),1)
        block=matched_batch(a,b,(row("1",1,0),),closed=4)
        for seq,before in (((block,),4),((block,),3),((block,block),5),
                           ((block,Batch(5,block.cases)),6),((block,),True)):
            with self.assertRaises(ValueError):
                adjudicate(seq,before=before)

    def test_bad_inputs(self):
        for bad in (1,False,1.0,Q(2),Q(1,2**33)):
            with self.assertRaises(ValueError):
                Observation("a",(Q(0),Q(1)),Q(1),bad)
        with self.assertRaises(ValueError):
            Choice(0,True)
        with self.assertRaises(ValueError):
            Batch(2,())
        with self.assertRaises(ValueError):
            matched_batch(rule(1,0),rule(1,1),[row("z",0,1)],closed=0)


class Series(unittest.TestCase):
    def test_partial_update_then_reversal(self):
        start=Supervisor(rule(0,0))
        first=start.advance(rule(1,1),(row("a",1,-1),),closed=0,before=1)
        self.assertEqual(first.active,rule(1,0))
        self.assertEqual(first.trace[-1].decision,"revise")
        self.assertEqual(first.trace[-1].challenger.selected,ADMISSION)
        self.assertIsNone(first.trace[-1].reversal)
        second=first.advance(rule(1,1),(row("b",-1,1),),closed=1,before=2)
        self.assertEqual(second.trace[-1].decision,"revert")
        self.assertEqual(second.active,start.active)
        self.assertIsNone(second.trace[-1].challenger)
        self.assertEqual(second.trace[-1].submitted,rule(1,1))
        self.assertEqual(second.trace[-1].reversal.n,1)
        third=second.advance(None,(row("c",1,1),),closed=2,before=3)
        self.assertEqual(third.trace[-1].decision,"missing")
        # Concurrent proposals may depend on the revoked rule. They are not
        # applied to a different parent without an explicit submission.
        self.assertEqual(third.active,start.active)
        again=second.advance(second.trace[-1].submitted,(row("c",1,1),),closed=2,before=3)
        self.assertEqual(again.trace[-1].decision,"revise")
        self.assertEqual(again.active,rule(1,1))
        self.assertEqual(start.trace,())
        with self.assertRaises(FrozenInstanceError):
            third.active=start.active

    def test_dont_roll_back_on_installation_data(self):
        first=Supervisor(rule(0,0)).advance(rule(1,1),(row("a",1,1),),closed=1,before=5)
        self.assertEqual(first.trace[-1].challenger.selected,BOTH)
        for item,time in ((row("b",-1,-1),4),(row("a",-1,-1),6)):
            with self.assertRaises(ValueError):
                first.advance(None,(item,),closed=time,before=7)
        second=first.advance(None,(row("b",1,-1),),closed=6,before=7)
        self.assertEqual(second.active,rule(1,0))
        self.assertEqual(second.trace[-1].reversal.selected,RETENTION)
        final=second.advance(rule(0,0),(row("c",1,0),),closed=8,before=9)
        self.assertEqual(final.trace[-1].decision,"reject")
        self.assertEqual(final.active,rule(1,0))
