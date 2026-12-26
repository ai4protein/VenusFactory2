"""Synthetic checks of the post hoc reachability diagnostic."""
import random
import unittest
from scripts.evidence_lab import lineage_reachability as reach


class TestReachability(unittest.TestCase):
    def test_equalities(self):
        self.assertEqual(reach.distances([0,50,0],[0]*16,[1]*16),dict(R=0,A=None,W=None))
        self.assertEqual(reach.distances([0,50,0],[1]*16,[1]*16),dict(R=None,A=0,W=None))
        self.assertEqual(reach.distances([0,50,0],[1]*16,[-1]*16),dict(R=None,A=1,W=0))
        self.assertEqual(reach.distances([0,50,0],[1,-1]*8,[1,-1]*8),dict(R=0,A=1,W=1))

    def test_nearby(self):
        rng=random.Random(8701)
        for _ in range(24):
            a,b=([rng.randint(-30,30) for _ in range(16)] for _ in range(2))
            u,w,v=rng.randint(-99,99),rng.randint(1,99),rng.randint(-99,99)
            near={reach.run.policy.gate([u+i,w+j,v+k],a,b)
                  for i in (-1,0,1) for j in (-1,0,1) for k in (-1,0,1)}
            values=reach.distances([u,w,v],a,b)
            self.assertEqual(near,{k for k,x in values.items() if x is not None and x<=1})

    def test_inheritance(self):
        initial=reach.run.INITIAL
        proposal=dict(initial,generate=[0,1,0,0,0,0,0,0])
        # A and W are attainable at the same admission. R is impossible.
        blocks=[dict(saving=[v]*16) for v in (1,-1,720000)]
        next_event=dict(before=initial,proposal=proposal,error=None,action="W",
                        gate=[0,50,0],scores=blocks)
        history=[dict(proposal=initial),next_event]
        d=reach.row(1,2,history,"search")
        self.assertEqual(d["nearest_inheritance"],1)
        self.assertEqual(d["local_headroom_pp"],1)
        next_event["proposal"]=initial
        self.assertIsNone(reach.row(1,2,history,"search")["nearest_inheritance"])

    def test_shared_folder(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch

        # This export shares a directory with its explanation and the
        # manifest. Neither should be interpreted as an extraneous CSV.
        with TemporaryDirectory() as tmp:
            base=Path(tmp)
            folder=base/"reachability"
            folder.mkdir()
            (folder/"README.md").write_text("Scope",encoding="utf-8")
            frozen={"calls":"lock"}
            lock={"decisions.json":"events"}
            def load(path):
                return {"frozen.json":frozen,"locked.json":lock,"decisions.json":{}}[path.name]
            def digest(path):
                return {"locked.json":"lock","decisions.json":"events"}.get(path.name,"h")
            with (patch.object(reach,"BASE",base),patch.object(reach.run,"ROOT",base),
                  patch.object(reach.run,"read",side_effect=load),
                  patch.object(reach.run,"digest",side_effect=digest),
                  patch.object(reach.run,"verify"),patch.object(reach,"summarize",return_value={}),
                  patch.object(reach,"project",return_value=[{"n":1}]),
                  patch.object(Path,"relative_to",return_value=Path("record"))):
                reach.run_check(write=True)
                (folder/"summary.json").touch()
                reach.run_check()
                target=folder/"decisions.csv"
                target.write_bytes(b"n\n2\n")
                with self.assertRaisesRegex(ValueError,"table changed"):
                    reach.run_check(write=True)
                self.assertEqual(target.read_bytes(),b"n\n2\n")
                (folder/"unrelated.csv").touch()
                with self.assertRaisesRegex(ValueError,"Unexpected diagnostic"):
                    reach.run_check(write=True)

    def test_failed_offer(self):
        initial=reach.run.INITIAL
        blocks=[dict(saving=[0]*16,supervision=dict(saving=[0]*16)) for _ in range(3)]
        failure=dict(before=initial,proposal=None,error="timeout",action="failed",gate_action="failed",
                     gate=[0,50,0],scores=blocks)
        history=[dict(proposal=initial)]+[failure]*4
        rows=reach.project({"histories":{str(p)+"-adaptive":history for p in range(1,13)}})
        self.assertEqual(len(rows),96)
        result=reach.summarize(rows)
        self.assertEqual(result["gate_2_4"]["valid"],0)
        self.assertEqual(result["search_2_5"]["room_pp"],0)
        self.assertEqual(result["gate_2_5"]["actions"],{"failed":48})


if __name__=="__main__":
    unittest.main()
