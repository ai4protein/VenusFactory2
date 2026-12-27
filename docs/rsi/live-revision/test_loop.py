from fractions import Fraction as Q
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import gate
import loop
import pilot
from exposure import Outcome

ONE = {"entry":1,"keep":1}
NONE = {"entry":0,"keep":0}
W = {"entry":1,"keep":0}


def outcomes(program,history,x,y,b,c):
    return gate.batch(program,history,(tuple(map(Q,(x,y,b,c))),))[0]


def panel(*values):
    return tuple(((Q(-1),Q(-1),Q(b),Q(c)),)*4 for b,c in values)


def fake(questions):
    return {s:dict(error=None,prompt_sha256=loop.digest(q),program=ONE,problems=[],
                   reconnections=0,https_retry=False,**dict.fromkeys(loop.delivery.COUNTERS))
            for s,q in questions.items()}


class Gate(unittest.TestCase):
    def test_refused_first(self):
        r = outcomes(gate.START,(),-1,-1,6,2)
        self.assertEqual(r.action,"R")
        after = outcomes(gate.START,(r,),-1,-1,6,2)
        self.assertEqual(after.action,"A")
        fixed = outcomes(gate.FIXED,(r,),-1,-1,6,2)
        self.assertEqual(fixed.action,"R")

    def test_trial_and_retention_errors(self):
        early = outcomes(gate.START,(),1,1,-5,-4)
        self.assertEqual(early.action,"W")
        self.assertEqual(outcomes(gate.START,(early,),1,1,-5,-4).action,"R")
        keep = outcomes(gate.START,(),1,1,8,-6)
        self.assertEqual(keep.action,"A")
        self.assertEqual(outcomes(gate.START,(keep,),1,1,8,-6).action,"W")
        withdrew = outcomes(gate.START,(),1,1,-3,6)
        self.assertEqual(withdrew.action,"W")
        revised = outcomes(gate.START,(withdrew,),2,2,-5,6)
        self.assertEqual(revised.action,"A")
        self.assertEqual(outcomes(gate.START,(),2,2,-5,6).action,"W")

    def test_seal(self):
        with self.assertRaises(ValueError):
            gate.Sealed((),"entry").choices(gate.START,((Q(),Q()),),(Q(),))
        a = outcomes(gate.START,(),0,1,-5,8)
        b = outcomes(gate.START,(),0,1,-5,-8)
        self.assertEqual(a.action,b.action)
        self.assertEqual(a.tried,outcomes(gate.START,(),0,1,5,8).tried)
        rows = ((Q(-1),Q(-1),Q(6),Q(2)),)*4
        self.assertEqual(gate.account(gate.batch(gate.START,(),rows))["actions"],"RRRR")

    def test_oracle(self):
        for p in (ONE,NONE,W,gate.START):
            for trial in range(-2,3):
                for audit in range(-2,3):
                    r = outcomes(p,(),1,0,trial,audit)
                    self.assertEqual(sum(r.costs(True))+r.gain,max(Q(),Q(trial,2),Q(trial+audit,2)))

    def test_intervention(self):
        e = loop.data()[0]
        other,drift = loop.reassign(e)
        self.assertEqual(loop.reassign(other)[0],e)
        for a,b in zip(e,other):
            self.assertEqual([r[:2] for r in a],[r[:2] for r in b])
            self.assertEqual(sorted(r[2:] for r in a),sorted(r[2:] for r in b))
        self.assertGreater(drift["changed"],0)


class Loop(unittest.TestCase):
    def test_actual_parent(self):
        # Four useful offers in wave one already move START, leaving a tie.
        tied = panel(*([(1,1)]*5))
        check = loop.Line(0,"linked",loop.play(gate.START,tied))
        check.step(dict(program=ONE,error=None),tied)
        self.assertEqual(check.path[0]["offers"],["0"]*4)
        self.assertEqual(check.action,"R")
        # With zero warmup value, the unconditional candidate gains in wave two.
        episode = panel((0,0),*([(1,1)]*4))
        line = loop.Line(0,"linked",loop.play(gate.START,episode))
        line.step(dict(program=ONE,error=None),episode)
        self.assertEqual(line.action,"A")
        self.assertEqual(line.program,ONE)
        line.step(dict(program=NONE,error=None),episode)
        self.assertEqual(line.action,"A")
        self.assertEqual(line.program,NONE)
        line.step(dict(program=ONE,error=None),episode)
        self.assertEqual(line.action,"R")
        ctx = json.loads(line.ask().splitlines()[-1])
        self.assertEqual((ctx["installed"],ctx["previous"]),(NONE,ONE))

    def test_failed_and_mask(self):
        e = loop.data()
        state = loop.Line(0,"masked",loop.play(gate.START,e[0]))
        state.step(dict(program=None,error="timeout"),e[1])
        self.assertEqual((state.program,state.history,state.action),(gate.START,(),"F"))
        self.assertEqual(len(state.reports),1)
        self.assertEqual(state.path[0]["base"],state.path[0]["realized"])

    def test_schedule_and_no_future(self):
        e = loop.data()
        r = loop.run(e,fake)
        self.assertEqual((len(r["slots"]),len(r["paths"])),(39,9))
        self.assertEqual(r["budget"]["counters"]["total_tokens"]["unknown"],39)
        paths = r["paths"]
        self.assertEqual(len(paths["0-linked"]["reports"]),5)
        self.assertEqual(len(paths["0-masked"]["reports"]),1)
        self.assertEqual(paths["0-linked"]["path"][0]["decisions"],
                         paths["0-reassigned"]["path"][0]["decisions"])
        self.assertEqual(r["slots"],loop.run(e[:-1]+(e[0],),fake)["slots"])
        for arm in loop.ARMS:
            for p in loop.SEQS:
                rows = paths[f"{p}-{arm}"]["path"]
                self.assertEqual([v["installed"] for v in rows[:-1]],
                                 [v["incumbent"] for v in rows[1:]])

    def test_interruption(self):
        with TemporaryDirectory() as folder:
            d = Path(folder)
            meta = loop.registration()
            pilot.prior(d,meta)
            (d/(meta["waves"][0][0]+".json")).touch()
            with self.assertRaises(ValueError):
                pilot.prior(d,meta)
        def stopped(q):
            jobs = fake(q)
            next(iter(jobs.values())).update(program=None,error="model_mismatch",
                                               problems=["model_mismatch"])
            return jobs
        result = loop.run(loop.data(),stopped)
        self.assertTrue(result["stopped"])
        self.assertEqual(len(result["slots"]),3)
