"""Perturb known-good synthetic receipts and release aggregates."""
from datetime import datetime,timedelta,timezone
from unittest import TestCase, main
from collections import Counter
import verify as v


class Checks(TestCase):
    def test_counts(self):
        p=v.load("optimistic.json")["restricted"]
        v.structure(p)
        for record in (dict(p,pairs=100),dict(p,components=0),dict(p,no_doi=99999),
                       dict(p,shared_families=1),dict(p,largest=79),
                       dict(p,flow=dict(p["flow"],extra=1))):
            with self.assertRaises(ValueError):v.structure(record)

    def test_retry_timing(self):
        t=datetime(2000,1,1,tzinfo=timezone.utc)
        z=dict(utc=t.isoformat(),query="1"*64,plan="test",kind="efetch",requested=3,attempt=1,
               failure="simulated")
        success=dict(utc=(t+timedelta(seconds=6)).isoformat(),query="1"*64,attempt=2,
                     kind="efetch",requested=3,returned=3,status=200,plan="test",
                     response="2"*64,saved="3"*64)
        def validate(rows):
            run=dict(events=rows,counts=dict(Counter(r.get("failure","ok") for r in rows)),
                     log_digest=v.sha(b"".join(map(v.wire,rows))))
            return v.attempts(run,"test")
        self.assertEqual(len(validate([z,success])),1)
        for group in [[z],[success],[z,dict(success,attempt=3)],[z,dict(success,status=400)],
                      [z,dict(success,returned=1)],[z,dict(success,utc=t.isoformat())],
                      [z,dict(success,utc=(t+timedelta(seconds=1)).isoformat())]]:
            with self.assertRaises(ValueError):validate(group)

    def test_protocols(self):
        for name,h in v.LOCKS.items():
            self.assertEqual(v.sha((v.HERE/name).read_bytes().replace(b"\r\n",b"\n")),h)


if __name__=="__main__":
    main()
