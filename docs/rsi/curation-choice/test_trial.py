"""Deterministic, article-free end-to-end tests of the approval study."""
from copy import deepcopy
import json
from pathlib import Path
from random import Random
import unittest
from tempfile import TemporaryDirectory

import replay
from corpus import HERE,save,log,sha,pack,value
from episodes import assess,methods,pairs
from writer import adapter,pin
from test_writer import fake
from actions import BASES, ABLATIONS, mask, decisions
from totals import terms,audit,consequences
from meter import usage


def panel(n,seed):
    rng = Random(seed)
    return [[[[rng.randrange(1001) for _ in range(3)]+[rng.randrange(2)]
              for _ in range(12)] for _ in range(3)] for _ in range(n)]


def example(root):
    sources = value(HERE/"sources.json")
    save_bytes = (HERE/"sources.json").read_bytes()
    (root/"sources.json").write_bytes(save_bytes)
    for name,entry in sources["files"].items():
        for filename in ("download","test_download"):
            if filename=="download" and name in ("la_test","li_test"):
                continue
            events = root/(filename+".jsonl")
            log(events,dict(key=name,state="requested"))
            log(events,dict(key=name,state="received",size=500,digest=entry["sha256"]))
    dev = [panel(6,w) for w in range(1,5)]
    opportunity = assess(dev)
    assert opportunity["passed"]
    # Many synthetic groups but only three distinct paper blocks.
    held = dict(act=panel(1,14)*40,ias=[panel(1,18)[0][:1]]*40)
    before = {k:sha(pack([[[r[:3] for r in p] for p in g] for g in groups]))
              for k,groups in held.items()}
    flow = dict(source=sha(save_bytes),forecasts=before,
                census=dict(act=40,ias=40,act_episodes=120,ias_episodes=40,capacity=True))
    screen = dict(methods=methods(),flow=flow,opportunity=opportunity,passed=True)
    split = save(root/"development.lock",dict(panel=save(root/"development.json",dev),
                 screen=save(root/"screen.json",screen),receipts=sha((root/"download.jsonl").read_bytes())))
    paths,records,events,_ = fake(dev)
    when = "2026-01-01T00:00:00+00:00"
    attempts = []
    for offset in range(0,39,3):
        batch = records[offset:offset+3]
        for rec in batch:
            rec.update(reconnections=0,seconds=2,observed_model=False,observed_effort=False,issues=[],
                       cost_usd=None,receipt_digest="e"*64,usage=dict(zip(adapter.COUNTS,[10,5,15,0,1])))
            attempts.append(dict(name=rec["case"],utc=when,event="reserved",prompt_digest=rec["request"]))
        for rec in batch:
            attempts.append(dict(name=rec["case"],utc=when,event=rec["status"],digest=sha(adapter.wire(rec))))
    stamps = dict(split=split,methods=pin(),policies=save(root/"policies.json",paths))
    for k,rows in (("requests",records),("attempts",attempts),("releases",events)):
        f = root/(k+".jsonl")
        for row in rows:
            log(f,row)
        stamps[k] = sha(f.read_bytes())
    signature = save(root/"programs.lock",stamps)
    lock = save(root/"test.lock",dict(programs=signature,held=save(root/"held.json",held),
                receipts=sha((root/"test_download.jsonl").read_bytes())))
    return signature,lock


class Trial(unittest.TestCase):
    def test_role_separation_and_provenance(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            sig,lock=example(p)
            programs,dev,held,balance=replay.opening_test(p,sig,lock)
            self.assertEqual(balance["all"]["valid"],37)
            self.assertEqual(balance["all"]["usage"]["total_tokens"],585)
            self.assertFalse(replay.conclusion(balance,{k:dict(passed=True) for k in held}))
            self.assertEqual(len(dev),4)
            self.assertEqual(len(programs),9)
            for name in ("requests.jsonl","held.json","policies.json","attempts.jsonl","test_download.jsonl",
                         "screen.json","development.json","test.lock","releases.jsonl","programs.lock"):
                path=p/name
                old=path.read_bytes()
                path.write_bytes(old+b" ")
                with self.assertRaises(ValueError):
                    replay.opening_test(p,sig,lock)
                path.write_bytes(old)
            report=value(p/"screen.json")
            held["ias"][0][0][0][0]+=1
            with self.assertRaises(ValueError):
                replay.verify_data(held,report)

    def test_usage_failure_and_missing(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            example(p)
            records,events = [list(map(json.loads,(p/(k+".jsonl")).read_bytes().splitlines()))
                              for k in ("requests","attempts")]
            records[1]["usage"]["total_tokens"]=None
            with self.assertRaises(ValueError):
                usage(records,events)
            events[4]["digest"]=sha(adapter.wire(records[1]))
            summary=usage(records,events)["all"]
            self.assertIsNone(summary["usage"]["total_tokens"])
            self.assertEqual(summary["known_usage"]["total_tokens"],570)
            self.assertEqual(summary["missing_usage"]["total_tokens"],1)
            records[1]["usage"]["total_tokens"]=16
            events[4]["digest"]=sha(adapter.wire(records[1]))
            with self.assertRaises(ValueError):
                usage(records,events)

    def test_independent_common_history(self):
        development = [panel(6,w) for w in range(1,5)]
        paths=fake(development)[0]
        test=panel(2,6)
        ss=[s for s,_ in pairs(test)]
        actions=decisions(paths,development,ss)
        self.assertEqual(actions["paired.0.warm"],actions["unaided.0.warm"])
        self.assertEqual(actions["paired.4.native"],actions["paired.4.warm"])
        self.assertEqual(actions["unaided.4.native"],actions["unaided.4.cold"])
        self.assertEqual(actions["base.screen"][0],"".join(str(s.index(min(s))) for s in ss))
        self.assertEqual(len(actions),60+len(BASES)+len(ABLATIONS)+64)
        modified=deepcopy(test)
        for g in modified:
            for p in g:
                for row in p[4:]:
                    row[3]=1-row[3]
        self.assertEqual(ss,[s for s,_ in pairs(modified)])
        self.assertNotEqual(audit(test,actions)[0],audit(modified,actions)[0])
        report=replay.evaluate("act",test,actions)
        self.assertFalse(report["passed"])
        for k,v in report["contrasts"].items():
            self.assertAlmostEqual(v["gain"],sum(v["writers"])/3,8,k)

    def test_ablation_is_structural(self):
        x=dict(adopt=["add","ea","ga"],revert=["sub","fa","er"])
        self.assertEqual(mask(x,ABLATIONS["conditional_adopt"]),
                          dict(adopt=["add",0,"ga"],revert=["sub",0,"er"]))
        self.assertEqual(mask(x,ABLATIONS["no_adopt"]),
                          dict(adopt=["add",0,0],revert=["sub",0,"er"]))
        self.assertEqual(mask(x,ABLATIONS["no_regret"]),
                          dict(adopt=["add",0,"ga"],revert=["sub",0,0]))
        self.assertEqual(x["adopt"][1],"ea")

    def test_contrast_signs(self):
        cases,required=terms()
        self.assertEqual(len(required["decision"]),12)
        self.assertEqual(len(required["sustained"]),8)
        self.assertEqual(len(required["attribution"]),7)
        self.assertEqual(set(cases)-set(sum(required.values(),[])),
                         {"reading_change","cold_change","native_change",
                          "vs_conditional_adopt","vs_conditional_revert"})
        q={"paired.0.warm":5,"paired.0.cold":3,"paired.4.warm":1,"paired.4.cold":6}
        def delta(label):
            return sum(c*q[k] for c,k in cases[label][1])
        self.assertEqual(delta("learning_0"),7)
        self.assertEqual(delta("from_start"),4)
        self.assertEqual(delta("cold_change"),-3)

    def test_misses_are_not_mutually_exclusive(self):
        row=consequences([[0,500,1000,1]]*12)
        self.assertEqual(row[0]["miss_adopt"],750000)
        self.assertEqual(row[0]["miss_revert"],1000000)
        self.assertEqual(row[0]["regret"],1000000)
        self.assertEqual(row[2]["regret"],0)
