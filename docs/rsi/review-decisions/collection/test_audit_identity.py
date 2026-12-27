from datetime import datetime,timezone,timedelta
import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from test_linkage import prior,pub
import audit_identity as a

def event(time,step=1):
    return dict(plan=a.IDENTITY,query="a"*64,requested=3,kind="esearch",status=200,
                attempt=step,utc=time.isoformat(),saved="0"*64,response="1"*64,bytes=300,returned=5)

class Checks(unittest.TestCase):
    def test_parent_coverage(self):
        ids=[str(x) for x in range(1,181)]
        rows=iter([dict(total=400,ids=ids),dict(total=201,ids=ids[1:]+["181"]),
                   dict(total=2,ids=["1","200"],missing_terms=1)])
        trace=a.trace({"a":[],"b":[]},[["a","b"]],lambda _:next(rows))
        self.assertEqual(trace["splits"],1)
        self.assertEqual(trace["flagged"],{"b"})
        self.assertEqual(trace["leaf"],{"1","200"})
        self.assertIsNone(trace["pools"]["a"])
        self.assertEqual(trace["seen"],set(ids)|{"181","200"})
        self.assertEqual(len(trace["seen"]-trace["leaf"]),180)
    def test_bad_schedules(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)
            (p/("a"*64+".json")).touch()
            z=datetime.now(timezone.utc)
            r=event(z)
            old=dict(r,failure="synthetic")
            del old["saved"]
            self.assertEqual(len(a.audit_log([r],p,a.IDENTITY)),1)
            ok=event(z+timedelta(seconds=6),2)
            a.audit_log([old,ok],p,a.IDENTITY)
            for group in ([r,ok],[old],[ok],[old,event(z+timedelta(seconds=.4),2)],
                          [old,event(z+timedelta(seconds=2),2)],[],[dict(r,status=429)]):
                with self.assertRaises(ValueError):a.audit_log(group,p,a.IDENTITY)
            (p/"orphan").touch()
            with self.assertRaises(ValueError):a.audit_log([r],p,a.IDENTITY)
    def test_replay_coverage(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)
            ids=["1","2"]
            token=a.key(a.w.request("efetch",ids))
            for seen in ([pub(1),pub(2)],[pub(1),pub(3)],[pub(1),pub(1)]):
                data=a.wire(seen)
                (p/(token+".json")).write_bytes(data)
                logs={token:[dict(kind="efetch",requested=2,returned=2,saved=a.digest(data))]}
                if seen[1]["pmid"]=="2":
                    self.assertEqual(a.read("efetch",ids,logs,set(),p),seen)
                else:
                    with self.assertRaises(ValueError):a.read("efetch",ids,logs,set(),p)
    def test_batched_quarantine(self):
        papers=[pub(i+1) for i in range(10)]
        q={r["title"]:[r["pmid"]] for r in papers}
        data=dict(queries=q,families={"x":["f",list(q),True]})
        before,k=a.variant(data,q,papers,prior(),set())
        self.assertEqual((before["eligible"],len(k)),(1,10))
        after,k=a.variant(data,q,papers,prior(),{next(iter(q))})
        self.assertEqual((after["eligible"],len(k)),(0,0))
    def test_related_doi(self):
        h=prior()
        t=pub(1,dois=[a.key("ab")])
        r=[dict(publication=a.key(str(i)),titles=[[a.key("Q"),[]]],related=[a.key("ab")]) for i in range(115)]
        import json
        with patch.object(a.past,"collect",return_value=r),patch.object(a.pre,"PUBLIC") as mock:
            mock.read_bytes.return_value=json.dumps(dict(review_aliases=a.digest(a.wire(r))))
            upgraded,stats=a.adjusted(h,[t])
            self.assertEqual(stats["matched_dois"],1)
            self.assertIn(a.key("ab"),upgraded[2])
            self.assertNotIn(a.key("ab"),h[2])
    def test_lock(self):
        self.assertEqual(a.immutable()["filtered"]["eligible"],118)
if __name__=="__main__":unittest.main()
