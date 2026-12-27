"""Only synthetic search receipts."""
from datetime import datetime,timezone,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs,urlsplit

import language_count as study


def fixture(values):
    return [dict(period=p,request=study.digest(study.endpoint(p).encode()),
                 attempt=1,transport="urllib",utc=datetime(2026,1,1,0,0,i,tzinfo=timezone.utc).isoformat(),
                 response="f"*64,count=n)
            for i,(p,n) in enumerate(zip(study.PERIODS,values,strict=True))]


class Counts(unittest.TestCase):
    def test_identity(self):
        for p in study.PERIODS:
            args = parse_qs(urlsplit(study.endpoint(p)).query)
            self.assertEqual(args["retmax"],["0"])
            self.assertIn("NOT english[la]",args["term"][0])
        with self.assertRaises(ValueError):
            study.endpoint("2020")

    def test_overlap(self):
        n = study.LIMIT
        data = study.check(fixture([n+4,n+6,2*n+5]))
        self.assertEqual(data["overlap"],5)
        self.assertEqual(data["shortfall"],[1,0])
        self.assertFalse(data["enough"])
        self.assertTrue(study.check(fixture([n,n,2*n]))["enough"])
        for bad in ((1,2,4),(10,12,11)):
            with self.assertRaises(ValueError):
                study.check(fixture(bad))

    def test_log(self):
        for field,v in (("attempt",2),("utc","2025-10-10"),("count",True),
                        ("request","f"*64),("items",[])):
            rows = fixture([1,1,2])
            rows[-1][field] = v
            with self.assertRaises(ValueError):
                study.check(rows)

    def test_retry(self):
        def content(n):
            return study.wire(dict(esearchresult=dict(count=str(n),idlist=[])))
        with TemporaryDirectory() as home:
            ledger = Path(home)/"log"
            class Clock:
                step = 0
                fromisoformat = staticmethod(datetime.fromisoformat)
                @classmethod
                def now(cls,tz):
                    cls.step += 1
                    return datetime(2026,1,1,tzinfo=tz)+timedelta(seconds=cls.step)
            with patch.object(study,"datetime",Clock), patch.object(study.time,"sleep"), patch.object(
                    study.client,"get",side_effect=[ConnectionError(),content(9),content(3),content(10)]) as get:
                x = study.collect(ledger)
                self.assertEqual(x["available"],[7,1])
                self.assertEqual(study.collect(ledger),x)
                self.assertEqual(get.call_count,4)
                self.assertEqual(x["attempts"][0]["error"],"ConnectionError")
