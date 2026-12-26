"""Focused contracts for the isolated lineage experiment."""
import json
from pathlib import Path
import random
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.evidence_lab import check_lineage as independent, run_lineage as run
from agent.scientist.evidence_lab import lineage as core


def example():
    return dict(generate=[1,2,3,-1,1,1,-1,1], mass=[45,30,15,10],
                trial=[1,2,-1,1,1,1,-1,-1], review=[1,0,2,-1,3,1,1,1,0], gate=[0,50,0])


def reply(rule=None):
    return json.dumps(dict(program=json.dumps(rule or example()),hypothesis="a",rationale="b",falsifier="c"))


def make(seed=1):
    r = random.Random(seed)
    return [[[r.randrange(11)*1000 for _ in range(16)] for _ in range(9)] for _ in range(6)]


PRIOR = [5000]*16


class Learner(unittest.TestCase):
    def test_integer_rounding(self):
        for n in range(1,50):
            for x in range(-61,62):
                self.assertEqual(core.rounded(x,n),round(x/n))

    def test_parser(self):
        self.assertEqual(core.parse(reply()), example())
        for k,v in (("gate",[-1,-1,1]),("gate",[1,True,1]),("mass",[100,1,0,0]),
                    ("mass",[0,100,0,0]),("generate",["0"]*8),("trial",[1]*9),("extra",[])):
            with self.assertRaises(ValueError):
                core.parse(reply(dict(example(),**{k:v})))
        with self.assertRaises(ValueError):
            core.parse(reply().replace('"hypothesis":','"hypothesis":"x","hypothesis":'))

    def test_parallel_reconstruction(self):
        rng = random.Random(71)
        for i in range(24):
            p={k:[rng.randrange(-100,101) for _ in range(n)] for k,n in core.LENGTH.items()}
            p["mass"]=[45,30,20,5]
            p["gate"][1]=abs(p["gate"][1])
            prior=[rng.randrange(10001) for _ in range(16)]
            data=make(i)
            self.assertEqual(core.replay(p,prior,data),independent.replay(p,prior,data))

    def test_mask_future(self):
        data=make()
        a=core.replay(example(),PRIOR,data)
        data[0][2]=[10000]*16
        b=core.replay(example(),PRIOR,data)
        self.assertEqual(a[0][:4],b[0][:4])
        self.assertEqual(a[0][5],b[0][5])
        data[0][1]=[0]*16
        c=core.replay(example(),PRIOR,data)
        self.assertEqual(c[0][:3],a[0][:3])
        self.assertEqual(c[0][5]=="R",a[0][5]=="R")

    def test_initial_and_replay_start(self):
        a=core.replay(run.INITIAL,PRIOR,make())
        self.assertTrue(all(r[0]==r[1]==[100]+[0]*15 and r[5]=="R" for r in a))
        data=make(4)
        s = core.Search(example(),PRIOR,memory=False)
        for q in data:
            s.start_review()
            self.assertEqual(s.length,0)
            for j in (0,3,6):
                s.observe(*q[j:j+3])
        self.assertEqual(s.n,54)
        self.assertTrue(all(not r.n for r in s.errors.values()))

    def test_ties(self):
        a=[100,-100]*8
        self.assertEqual(core.gate([0,50,0],a,a),"R")
        self.assertEqual(core.gate([0,50,0],[1]*16,[-1]*16),"W")
        self.assertEqual(core.gate([-1,50,0],a,[5]*16),"A")

    def test_gate_fraction(self):
        r=random.Random(820)
        for n in (2,16):
            for _ in range(200):
                a,b=([r.randrange(-10**9,10**9) for _ in range(n)] for _ in range(2))
                spec=[r.randint(-100,100),r.randint(0,100),r.randint(-100,100)]
                self.assertEqual(core.gate(spec,a,b),independent.gate(spec,a,b))

    def test_pure_gate_upgrade(self):
        old=example()
        proposed=dict(old,gate=[0,0,0])
        blocks=[[make(i) for i in range(16)]]*3
        # A disjoint earlier action stream where the initial gain is misleading.
        differences=[10,10,-2,-2,-2,-2,-2,-2]*2
        with patch.object(run,"past_gains",return_value=[differences]):
            e=run.transition(old,proposed,None,PRIOR,blocks,2,"adaptive",[{}])
        self.assertEqual(e["action"],"R")
        self.assertEqual(e["gate_action"],"A")
        self.assertEqual(e["retained"],proposed)
        self.assertEqual(e["gate"],old["gate"])

    def test_offer_history_and_mask(self):
        blocks=[[make(i+1) for i in range(16)]]*3
        a=run.transition(run.INITIAL,example(),None,PRIOR,blocks,1,"adaptive",[])
        self.assertEqual(a["gate_action"],"initialize")
        self.assertEqual(a["retained"],example())
        d={k:run.diagnostic(a,k,"x",2,0) for k in run.ARMS}
        self.assertNotIn("branch",d["blind"])
        self.assertEqual(d["adaptive"],d["fixed"])
        self.assertNotEqual(d["mixed"]["branch"],d["adaptive"]["branch"])
        self.assertEqual(len(json.dumps(d["mixed"])),len(json.dumps(d["adaptive"])))
        b=run.transition(example(),None,"timeout",PRIOR,blocks,2,"adaptive",[a])
        self.assertEqual(b["retained"],example())
        self.assertEqual(b["action"],"failed")
        self.assertEqual(b["gate_action"],"failed")

    def test_C_is_not_used_for_installation(self):
        rule=example()
        blocks=[[make(i+j) for i in range(16)] for j in range(3)]
        history=[run.transition(run.INITIAL,rule,None,PRIOR,blocks,1,"adaptive",[])]
        offer=dict(rule,generate=[-10]*8,gate=[80,0,-10])
        a=run.transition(rule,offer,None,PRIOR,blocks,2,"adaptive",history)
        blocks[2]=[make(i+200) for i in range(16)]
        b=run.transition(rule,offer,None,PRIOR,blocks,2,"adaptive",history)
        self.assertEqual(a["retained"],b["retained"])
        self.assertEqual(a["scores"][:2],b["scores"][:2])
        self.assertNotEqual(a["scores"][-1],b["scores"][-1])

    def test_roundtrip(self):
        planned=([{}],PRIOR,{1:[[make(i) for i in range(16)]]*6})
        def fake(row,prompt,fields,evidence):
            self.assertTrue(evidence)
            self.assertEqual(set(fields),core.FIELDS)
            row.update(exit=0,input_tokens=105,output_tokens=80,total_tokens=185)
            return reply()
        with TemporaryDirectory() as tmp, patch.object(run,"BASE",Path(tmp)), \
                patch.object(run,"design",return_value=planned), patch.object(run,"PATHS",[1]), \
                patch.object(run,"GENERATIONS",[1,2]), patch.object(run,"description",return_value={}):
            run.register()
            expected=run.collect(fake,Path(tmp))
            self.assertEqual(expected,run.collect(base=Path(tmp)))
            self.assertEqual(len(expected["usage"]),4)
            with self.assertRaises(ValueError):
                run.collect(fake,Path(tmp))
            next((Path(tmp)/"calls").glob("*.json")).write_text("{}")
            with self.assertRaises((ValueError,KeyError)):
                run.collect(base=Path(tmp))

    def test_usage_and_failed_delivery(self):
        with TemporaryDirectory() as tmp:
            def fake(row,prompt,fields,evidence):
                row.update(error="timeout")
            p=Path(tmp)/"t.json"
            prog,err,use=run.answer(p,"t","text",fake)
            self.assertEqual((prog,err,use["total_tokens"]),(None,"timeout",None))
            data=json.loads(p.read_bytes())
            data["total_tokens"]=0
            p.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                run.answer(p,"t","text",fake)


if __name__=="__main__":
    unittest.main()
