"""Whole-experiment checks on artificial gains with a local stub."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

import evolution as e
import run_editor as r

PLAN = dict(seed="c4"*32, profile=r.PROFILE)


def data():
    x = np.random.default_rng(193).integers(-2000000,2000000,size=(2,90,8,3,2))
    x[...,1] = abs(x[...,1])
    return {"blocks":[1,2]*30,"statistics":dict(zip(e.PARENTS,x.tolist()))}


def simulate(row, prompt, fields, evidence):
    if not evidence or set(fields) != {"hypothesis","program","rationale","falsifier"}:
        raise RuntimeError("unexpected profile")
    row.update(input_tokens=93,cached_input_tokens=31,output_tokens=19,reasoning_output_tokens=7,
               total_tokens=112,exit=0)
    if row["id"].startswith("g1-p02-"):
        return "{}"
    if row["id"].startswith("g2-p05-"):
        row.pop("exit")
        row.update(error="timeout")
        return None
    text = json.dumps(dict(e.s.DEFAULT,edit=["mul",0.25,"m"]))
    return json.dumps(dict(program=text,hypothesis="synthetic",rationale="fixture",falsifier="test"))


class Replay(unittest.TestCase):
    def test_distinct_groups_and_binding(self):
        panel = data()
        order = []
        for g in range(1,6):
            rows,n = e.inputs(panel,PLAN["seed"],1,g)
            self.assertEqual(len(n),12)
            order.extend(rows[0,:,0,0,0].tolist())
            x,a = e.details(e.s.DEFAULT,rows,"x",False)
            y,b = e.details(e.s.DEFAULT,rows,"x",True)
            self.assertEqual(a,0)
            self.assertGreater(b,0)
            self.assertEqual([t[:4] for t in x],[t[:4] for t in y])
            self.assertEqual([t[5:7] for t in x],[t[5:7] for t in y])
            self.assertNotEqual(x,y)
        self.assertCountEqual(order,[r[0][0][0] for r in panel["statistics"]["adjusted"]])

    def test_large_cohorts_are_exhaustive_and_do_not_recycle(self):
        for n in (300,360,420):
            counts = [1,2,3]*(n//3)
            x = np.zeros((sum(counts),8,3,2),dtype=np.int64)
            x[:,0,0,0] = np.arange(len(x))
            panel = dict(blocks=counts,statistics=dict.fromkeys(e.PARENTS,x))
            indexes = []
            for round_ in range(1,6):
                rows,sizes = e.inputs(panel,PLAN["seed"],4,round_)
                self.assertEqual(len(sizes),n//5)
                indexes.extend(rows[0,:,0,0,0].tolist())
                _, _, values = e.install(e.s.DEFAULT,e.s.DEFAULT,(rows,sizes))
                self.assertEqual(values,[0]*6)
            self.assertCountEqual(indexes,range(len(x)))

    def test_incumbent_controls_replacement(self):
        batch = e.inputs(data(),PLAN["seed"],2,2)
        for trial,keep,c in ((0,1,"R"),(1,0,"W"),(1,1,"A")):
            parent = dict(edit=0,trial=trial,keep=keep)
            child = dict(edit="d",trial=1-trial,keep=1-keep)
            result,actual,changes = e.install(parent,child,batch)
            self.assertEqual(c,actual)
            self.assertEqual(len(changes),6)
            self.assertEqual(result,child if c=="A" else parent)
            self.assertEqual(e.install(parent,None,batch)[1],"failed")

    def test_blinded_paths(self):
        panel = data()
        with TemporaryDirectory() as tmp,redirect_stdout(io.StringIO()):
            base = Path(tmp)
            r.save(base/"registration.json",PLAN)
            ledger = r.replay(base,panel,PLAN,"synthetic",simulate)
            self.assertEqual(ledger,r.replay(base,panel,PLAN,"synthetic"))
            self.assertEqual(len(ledger["order"][0]),12)
            self.assertEqual(sum(len(v) for v in ledger["history"].values()),420)
            self.assertEqual(ledger["history"]["2-real"][0]["action"],"failed")
            self.assertIsNone(ledger["history"]["5-rotated"][1]["child"])
            self.assertEqual(ledger["history"]["5-real"][1]["action"],"failed")
            for path in range(1,13):
                for g in range(1,5):
                    true,rotated,same,repeat,masked,hidden,fixed = [ledger["history"][f"{path}-{a}"][g] for a in e.ARMS]
                    for alt in (same,repeat,hidden):
                        self.assertEqual(alt["parent"],true["parent"])
                    self.assertNotEqual(true["slot"],repeat["slot"])
                    def prompt(entry):
                        return r.read(base/"calls"/(entry["slot"]+".json"))["prompt"]
                    self.assertEqual(prompt(true),prompt(repeat))
                    self.assertNotEqual(prompt(true),prompt(same))
                    if g==1:
                        self.assertEqual(true["slot"],fixed["slot"])
                        self.assertEqual(true["slot"],masked["slot"])
                        self.assertEqual(true["slot"],hidden["slot"])
                        self.assertEqual(rotated["slot"],same["slot"])
                    if g==2:
                        self.assertEqual(masked["slot"],hidden["slot"])
                        if path!=5:
                            self.assertNotEqual(prompt(true),prompt(hidden))
                    visible = json.loads(prompt(true)[len("synthetic"):])
                    concealed = json.loads(prompt(hidden)[len("synthetic"):])
                    for rec in visible["previous"]:
                        if rec["outer"] is not None:
                            self.assertIsNotNone(rec["outer"]["audit"])
                            rec["outer"]["audit"] = None
                    self.assertEqual(visible,concealed)
                    self.assertEqual(true["reassigned"],0)
                    self.assertGreater(same["reassigned"],0)
            with self.assertRaisesRegex(ValueError,"Closed study"):
                r.replay(base,panel,PLAN,"synthetic",simulate)
            path = next((base/"calls").glob("*.json"))
            path.write_bytes(path.read_bytes()+b" ")
            with self.assertRaisesRegex(ValueError,"Replay mismatch"):
                r.replay(base,panel,PLAN,"synthetic")

    def test_fixed_supervisor_only_changes_vote(self):
        batch = e.inputs(data(),PLAN["seed"],1,2)
        child = dict(edit="d",trial=1,keep=1)
        for a,b in ((0,1),(1,0),(1,1)):
            parent = dict(edit=0,trial=a,keep=b)
            new,action,d = e.install(parent,child,batch,fixed=True)
            self.assertEqual(d,e.install(parent,child,batch)[2])
            ref = "R" if sum(d[:2])<=0 else "W" if sum(d[:4])<=0 else "A"
            self.assertEqual(action,ref)
            self.assertEqual(new,child if ref=="A" else parent)

    def test_outer_final_cannot_change_installation(self):
        rows,n = e.inputs(data(),PLAN["seed"],5,3)
        parent = dict(e.s.DEFAULT)
        child = dict(edit="m",trial=1,keep=1)
        out = e.install(parent,child,(rows,n))
        altered = rows.copy()
        altered[:,sum(n[:8]):] = 0
        new = e.install(parent,child,(altered,n))
        self.assertEqual(out[:2],new[:2])
        self.assertEqual(out[2][:4],new[2][:4])
        self.assertNotEqual(out[2][4:],new[2][4:])

    def test_permutation_is_not_a_pure_error_label_control(self):
        rows,_ = e.inputs(data(),PLAN["seed"],4,1)
        true,_ = e.details(e.s.DEFAULT,rows,"x",False)
        mixed,_ = e.details(e.s.DEFAULT,rows,"x",True)
        self.assertNotEqual([x[4] for x in true],[x[4] for x in mixed])
        self.assertEqual([x[3] for x in true],[x[3] for x in mixed])

    def test_identical_tables_are_shared_except_repeat(self):
        blank = np.zeros((2,12,8,3,2),dtype=np.int64)
        prior = [{"installed":e.s.DEFAULT,"action":"initial"}]
        past = {f"{p}-{a}":prior for p in range(1,13) for a in e.ARMS}
        blocks = {(p,1):(blank,[1]*12) for p in range(1,13)}
        jobs,meta = r.allocate("test",past,2,PLAN["seed"],blocks)
        self.assertEqual(len(jobs),24)
        for p in range(1,13):
            slots = [meta[p,a][0] for a in e.ARMS]
            self.assertEqual(len(set(slots[:3])),1)
            self.assertNotEqual(slots[0],slots[3])
            self.assertEqual(slots[0],slots[4])
            self.assertEqual(slots[0],slots[5])

    def test_outer_feedback_is_specific_and_delayed(self):
        for act, value, err, regret in (
                ("R", 3, "false_refusal", 2.5), ("A", -1, "false_acceptance", 0.5),
                ("W", 3, "false_withdrawal", 1.5), ("R", -3, "none", 1),
                ("A", 0, "tie", 0)):
            record = dict(action=act,child=e.s.DEFAULT,
                          differences=[100000*k for k in (1,2,2,2,value,value)])
            visible = e.outer_record(record,False)
            self.assertEqual(visible["audit"]["error"],err)
            self.assertEqual(visible["audit"]["regret"],regret)
            self.assertEqual(e.outer_record(record,True),dict(visible,audit=None))
            unseen = dict(record,differences=record["differences"][:4]+[-2,-2])
            self.assertEqual(e.outer_record(record,True),e.outer_record(unseen,True))
        for action in ("initial","failed"):
            self.assertIsNone(e.outer_record(dict(action=action),False))

    def test_contradictory_delivery(self):
        with TemporaryDirectory() as tmp:
            for key,val in (("model_unavailable",True),("error","timeout"),("version",[])):
                def invalid(row,*args,**kwargs):
                    result = simulate(row,*args,**kwargs)
                    row[key] = val
                    return result
                target = Path(tmp)/(key+".json")
                with self.assertRaises(ValueError):
                    r.response(target,key,"malformed",invalid)
                self.assertTrue(target.is_file())

    def test_registration_changes_during_call(self):
        with TemporaryDirectory() as tmp,redirect_stdout(io.StringIO()):
            base = Path(tmp)
            r.save(base/"registration.json",dict(PLAN,seed="d4"*32))
            with self.assertRaisesRegex(ValueError,"Registration changed"):
                r.replay(base,data(),PLAN,"synthetic",simulate)
            self.assertFalse((base/"sealed.json").exists())

    def test_usage_subtotals(self):
        with TemporaryDirectory() as tmp:
            for k in ("reasoning_output_tokens","cached_input_tokens"):
                def invalid(row,*args,**kwargs):
                    result = simulate(row,*args,**kwargs)
                    row[k]=1000
                    return result
                target = Path(tmp)/(k+".json")
                with self.assertRaisesRegex(ValueError,"Invalid usage"):
                    r.response(target,k,"malformed",invalid)
                self.assertTrue(target.is_file())

    def test_refuse_ambiguous_requests(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            folder = base/"calls"
            folder.mkdir()
            (folder/"a.pending").touch()
            with self.assertRaisesRegex(ValueError,"interrupted"):
                r.replay(base,data(),PLAN,"synthetic",simulate)


if __name__=="__main__":
    unittest.main()
