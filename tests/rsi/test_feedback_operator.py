"""Unit and replay tests use artificial offers only."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from scripts.evidence_lab import run_feedback_operator as run

p = run.policy


def program():
    return {k:[1, 100, 1000, 1, 0, 0] for k in p.ACTIONS}


def reply(value):
    return json.dumps(dict(hypothesis="question", rationale="why", falsifier="condition",
                           program=json.dumps(value)))


def fixture():
    sample=[(30,0,1000,0), (40,1000,0,-1000), (50,1000,-1000,1000),
            (-30,0,-1000,0),(-40,1000,0,1000),(-50,1000,-1000,-1000)]
    return {}, sample, {c:[sample]*15 for c in run.PATHS}


class Decisions(TestCase):
    def test_switch_and_abstain(self):
        _,rows,_=fixture()
        table=p.fit(program(),p.gains(rows))
        self.assertEqual([p.decide(table,*row[:3]) for row in rows],
                         [(True,True),(True,False),(True,True),(False,False),(True,True),(True,False)])
        self.assertEqual(p.decide(table,0,0,1000),(False,False))
        self.assertEqual(p.decide(table,30,0,-1000),(True,False))

    def test_threshold_and_pooling(self):
        choice=program()
        choice["reject"]=[1,100,1000,2,500,1]
        rows=[(20,-1000,1000,0),(-30,0,0,-1000)]
        table=p.fit(choice,p.gains(rows))
        self.assertFalse(p.decide(table,20,-1000,0)[0])
        rows[1]=(-30,0,1000,0)
        table=p.fit(choice,p.gains(rows))
        self.assertTrue(p.decide(table,20,-1000,0)[0])
        choice["reject"][-1]=0
        self.assertFalse(p.decide(p.fit(choice,p.gains(rows)),20,-1000,0)[0])

    def test_reject_uses_no_future_features(self):
        model=program()
        model["reject"][0]=16
        with self.assertRaises(ValueError):
            p.parse(reply(model))
        model["reject"][0]=True
        with self.assertRaises(ValueError):
            p.parse(reply(model))
        self.assertEqual(p.parse(reply(program())),program())

    def test_actions_before_c(self):
        _,rows,_=fixture()
        good,bad=[rows[0]],[(-10,0,0,0),(30,0,-1000,0)]
        feedback=p.gains(rows)
        for blocks, action in (([good,good,bad],"accept"),([good,bad,good],"rollback"),
                               ([bad,good,good],"reject")):
            event=p.step(p.INITIAL,program(),None,feedback,blocks,2)
            self.assertEqual(event["action"],action)
        self.assertEqual(p.step(program(),None,"timeout",feedback,[good]*3,3)["retained"],program())

    def test_rule_stays_when_unsupported(self):
        _,rows,_=fixture()
        plain=p.fit(p.INITIAL,p.gains(rows))
        self.assertEqual(p.assess(plain,rows)["loss"],5000)
        for h,x,y,_ in rows:
            self.assertEqual(p.decide(plain,h,x,y),(x>0,x>0 and x+y>0))


class Collection(TestCase):
    def test_shared_calls_and_lock(self):
        calls=[]
        def deliver(row,prompt,fields,evidence):
            calls.append(row["id"])
            row.update(exit=0,input_tokens=10,output_tokens=2,total_tokens=12)
            return "broken" if row["id"]=="g3-p4" else reply(program())

        with TemporaryDirectory() as d, patch.object(run.episodes,"development",side_effect=fixture), \
                patch.object(run,"inputs",return_value={"stub":"v1"}), \
                patch.object(run,"BASE",Path(d)), redirect_stdout(StringIO()):
            original=run.collect(deliver,2)
            self.assertEqual(len(calls),60)
            self.assertEqual(original["histories"]["4"][2]["error"],"invalid_program")
            self.assertEqual(run.collect(deliver),original)
            self.assertEqual(len(calls),60)
            target=Path(d)/"calls/g1-p1.json"
            data=run.read(target)
            data["total_tokens"]=99
            target.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                run.collect()

    def test_no_replacement(self):
        with TemporaryDirectory() as d, patch.object(run,"BASE",Path(d)):
            folder=Path(d)/"calls"
            folder.mkdir()
            (folder/"g1-p1.pending").write_text("{}")
            with self.assertRaises(ValueError):
                run.collect()
