import unittest
from copy import deepcopy

import project_panels as s
from test_panels import inputs,fake


class Boundaries(unittest.TestCase):
    def test_guard(self):
        for stage in ("support","endpoint"):
            schedule,source=inputs(stage)
            seen=s.slots(schedule,stage)
            self.assertEqual(set(source),seen)
            check=s.guard(stage,seen)
            s.probe(check,stage)
            check("open",(str(s.corpus.paths(min(seen))[1]),"rb",0))
            check("open",(s.plan.seed_file(stage),"rb",0))
            check("open",(s.questions(stage),"wb",0))
            with self.assertRaises(PermissionError):
                check("open",(str(s.corpus.paths(380)[1]).encode(),"rb",0))
            with self.assertRaises(PermissionError):
                check("open",(s.PRIVATE.parent/"other"/"drafts.json","rb",0))
            for event in ("socket.connect","socket.getaddrinfo","subprocess.Popen","os.system"):
                with self.assertRaises(PermissionError):
                    check(event,())

    def test_overlap(self):
        schedule,_=inputs("support")
        g=next(iter(schedule.values()))
        g["held"][0][0]=g["histories"][0]["audit"][0][0]
        for stage in ("support","endpoint"):
            with self.assertRaises(ValueError):
                s.slots(schedule,stage)

    def test_sizes(self):
        for stage in ("support","endpoint"):
            data=fake(stage)
            summary=dict(strata={g:dict(histories=3,evaluation=3,audit_contexts=21,delay_contexts=15,
                                        held_contexts=9) for g in data})
            self.assertEqual(s.audit_sizes(data,stage,summary),72 if stage=="support" else 18)
            for k in ("histories","audit_contexts","delay_contexts") if stage=="support" else (
                    "evaluation","held_contexts"):
                other=deepcopy(summary)
                other["strata"]["classes"][k]+=1
                with self.assertRaises(ValueError):
                    s.audit_sizes(data,stage,other)

    def test_receipt(self):
        routes={f"route_{g}_{i:02}.json":"a"*64 for g in s.plan.p.GROUPS for i in range(12)}
        obj=dict(plan="c"*64,projection="d"*64,support="e"*64,routes=routes,
                 checks=["scalar","all_fields","all_offsets"],decision_ledger="b"*64)
        args=("d"*64,"e"*64,"b"*64)
        s.verify_receipt(obj,*args)
        for k in obj:
            with self.assertRaises(ValueError):
                s.verify_receipt(dict(obj,**{k:""}),*args)
        for k in (0,1,2):
            other=list(args)
            other[k]="0"*64
            with self.assertRaises(ValueError):
                s.verify_receipt(obj,*other)
        for stage,proof in (("endpoint",None),("other",None),("support","0"*64)):
            with self.assertRaises(ValueError):
                s.barrier(stage,args[0],proof)
        s.barrier("support",args[0],None)
