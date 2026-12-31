import os
import unittest
from unittest.mock import patch

import evaluate as e
from test_panels import fake


class Phase(unittest.TestCase):
    def test_isolation(self):
        for op in ("--plan","--score","--verify"):
            r,w=e.permitted(op)
            self.assertEqual(len(r),len(set(r)))
            self.assertFalse(set(r)&set(w))
            gate=e.f.guard(r,w)
            self.assertIn(e.f.VERIFIED,r)
            for p in (e.DATA,e.END):
                self.assertEqual(p in r,op!="--plan")
            for p in (e.f.PRIVATE/"positions",e.f.m.STUDY/"effects.lock",
                      e.f.m.STUDY/"questions_support_00.json"):
                with self.assertRaises(PermissionError):
                    gate("open",(str(p),"r",os.O_RDONLY))
            if op=="--verify":
                self.assertFalse(w)
            elif op=="--plan":
                self.assertEqual(w,[e.LOCK])
            else:
                self.assertEqual(set(w),{e.REPORT,*(e.HERE/k for k in e.TABLES)})
        with self.assertRaises(ValueError):
            e.permitted("--reset")

    def test_respondent_counts(self):
        data=fake("endpoint")
        x,y=e.f.GROUPS
        data[x]=[data[x][0]]*20
        data[y]=[data[y][0]]*15+[{"held":data[y][0]["held"]*1+[data[y][0]["held"][0]]}]
        flags={x:dict(journal=[1]*4+[0]*16,quota=[3]*20),y:dict(journal=[1]*2+[0]*14,quota=[3]*15+[4])}
        info={x:dict(evaluation=20,held_prior=4),y:dict(evaluation=16,held_prior=2)}
        key=e.sha(b"dummy")
        proof=dict(stage="endpoint",decisions=key,plan=e.f.PROJECTION,payload=key,seed="test",
                   reviews=36,questions=109)
        inputs={e.END:proof,e.DATA:data,e.HERE/"projection.lock":dict(seeds=dict(endpoint="test")),
                e.HERE/"overlap.json":dict(flags=flags),e.HERE/"placement.json":dict(summary=dict(strata=info))}
        with patch.object(e,"read",return_value=b"dummy"),patch.object(e.f,"inspect",side_effect=inputs.__getitem__):
            self.assertEqual(e.panels(),(data,flags))
            for k in proof:
                v=proof[k]
                proof[k]=None
                with self.assertRaises(ValueError):
                    e.panels()
                proof[k]=v
            flags[y]["quota"].reverse()
            with self.assertRaises(ValueError):
                e.panels()
