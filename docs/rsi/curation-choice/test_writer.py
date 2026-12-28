import json
import unittest
from copy import deepcopy

from brief import shown,prompt,decode
from writer import run,reconstruct,Gate,RAW,sha,pin


def data():
    return [[[[[200+g,100*t+v,5*t,0] for v in range(12)]
              for t in (2,4,6)] for _ in range(6)] for g in (1,2,3,4)]


def fake(waves):
    markup = []
    sent = []
    events = []
    def record(event,**fields):
        events.append(dict(event=event,**fields))
    def send(jobs):
        reply=[]
        for k,body,_,_ in jobs:
            fail = k in ("start-1","round-3-0-paired")
            rule = None if fail else dict(adopt=len(sent)%6,revert="y")
            row = dict(case=k,status="invalid_expression" if fail else "valid",
                       request=sha(body.encode()),rule=rule,requested="gpt-6.3-astra",effort="ultra")
            markup.append(body)
            reply.append(row)
            sent.append(row)
        return reply
    policies = run(waves,send,record)
    return policies,sent,events,markup


class Schedule(unittest.TestCase):
    def test_permutation(self):
        rows = [[[x,7,5],[10+x,20+x,30+x]] for x in range(18)]
        original = deepcopy(rows)
        p=shown(rows,"permuted",1,2)
        self.assertEqual(rows,original)
        self.assertEqual([r[0] for r in p],[r[0] for r in rows])
        self.assertEqual(sorted(t[1] for t in p),[r[1] for r in rows])
        self.assertNotEqual(p,rows)
        self.assertNotEqual(p,shown(rows,"permuted",1,1))
        self.assertEqual(shown(rows,"unaided",1,2),[])

    def test_examples(self):
        q = [[[10,0,5],[0,70,5]]]
        self.assertEqual(json.loads(prompt(Gate(RAW),[],q).splitlines()[-1]),[[*q[0],1]])
        self.assertNotIn("70,5",prompt(Gate(RAW),[],[]))
        self.assertEqual(decode({"program":json.dumps(RAW)}),RAW)

    def test_schedule(self):
        panels=data()
        paths,records,events,body=fake(panels)
        self.assertEqual(paths,reconstruct(panels,records,events))
        self.assertEqual(len(paths),9)
        self.assertEqual(len(records),39)
        self.assertEqual(len(events),9)
        self.assertEqual(len(set(body[:3])),1)
        self.assertEqual(len(pin()),64)
        for i in range(3,39,3):
            self.assertEqual({r["case"].split("-")[-1] for r in records[i:i+3]},
                             {"paired","permuted","unaided"})
        for v in paths:
            if v["line"]==1:
                self.assertTrue(v["invalid"][0])
                self.assertEqual(v["rules"][0],RAW)
            if v["line"]==0 and v["arm"]=="paired":
                self.assertEqual(v["invalid"],[False,False,False,True,False])
                self.assertEqual(v["rules"][3],v["rules"][2])
        with self.assertRaises(ValueError):
            reconstruct(panels,records[:-1],events)
        with self.assertRaises(ValueError):
            reconstruct(panels,records+records[:1],events)
        with self.assertRaises(ValueError):
            reconstruct(panels,records,events[:-1])
        records[6]["request"]="0"*64
        with self.assertRaises(ValueError):
            reconstruct(panels,records,events)

    def test_future_has_no_effect(self):
        d=data()
        p=fake(d)[3]
        d[-1][0][0][0][0]=999
        q=fake(d)[3]
        self.assertEqual(p[:30],q[:30])
        self.assertNotEqual(p[-9:],q[-9:])
