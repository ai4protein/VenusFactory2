import json
from pathlib import Path
import tempfile
import unittest
import urllib.error
from urllib.parse import parse_qs

import catalogue as c


def article(n):
    return c.pack(dict(hitCount=n,request={"queryString":c.QUERY.format(2023),"resultType":"IDLIST"},
                       resultList={"result":[{}] if n else []}))


class ReviewSource(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dest=Path(t.name).resolve()/"ledger"
        self.path=c.search(2023)

    def request(self,series,**kwargs):
        pending=list(series)

        def opener(url,_):
            self.assertEqual(url,c.API+self.path)
            value=pending.pop(0)
            if type(value) is int:
                raise urllib.error.HTTPError(url,value,"not retained",{},None)
            if isinstance(value,Exception):
                raise value
            return value

        s=c.Session(self.dest,opener,lambda _:None)
        try:
            return s.obtain(self.path,"count-2023",**kwargs)
        finally:
            s.close()

    def logs(self):
        return [json.loads(v) for v in self.dest.read_bytes().splitlines()]

    def test_query(self):
        self.assertEqual(parse_qs(self.path.split("?")[1]),dict(
            query=[c.QUERY.format(2023)],format=["json"],resultType=["idlist"],pageSize=["1"]))
        with self.assertRaises(ValueError):
            c.search(2019)

    def test_wrong_year(self):
        with self.assertRaises(ValueError):
            c.count_page(article(2),2024)

    def test_count(self):
        for n in (0,1,3102):
            self.assertEqual(c.count_page(article(n),2023),n)
        for n in [True,-1,3.5,110000]:
            with self.assertRaises(ValueError):
                c.count_page(article(n),2023)

    def test_duplicate_count_record(self):
        x=json.loads(article(3))
        x["resultList"]["result"].append({})
        with self.assertRaises(ValueError):
            c.count_page(c.pack(x),2023)

    def test_duration(self):
        self.assertEqual(self.request([TimeoutError(),502,b"payload"]),b"payload")
        items=self.logs()
        self.assertEqual([e["attempt"] for e in items],[1,1,2,2,3,3])
        self.assertEqual(items[-1]["sha256"],c.sha(b"payload"))
        self.assertNotIn(b"payload",self.dest.read_bytes())

    def test_rate_limit_terminal(self):
        with self.assertRaises(urllib.error.HTTPError):
            self.request([429,b"wrong"])
        self.assertEqual(len(self.logs()),2)
        self.assertEqual(self.logs()[-1]["http"],429)

    def test_denial_terminal(self):
        with self.assertRaises(urllib.error.HTTPError):
            self.request([403],missing=True)
        self.assertEqual(len(self.logs()),2)

    def test_permanent_error(self):
        with self.assertRaises(urllib.error.HTTPError):
            self.request([404])
        self.assertEqual(len(self.logs()),2)

    def test_missing(self):
        self.assertIsNone(self.request([410],missing=True))
        self.assertEqual(self.logs()[-1]["event"],"failed")

    def test_preserve(self):
        self.request([b"ok"])
        saved=self.dest.read_bytes()
        with self.assertRaises(FileExistsError):
            self.request([b"new"])
        self.assertEqual(self.dest.read_bytes(),saved)

    def test_over_limit(self):
        with self.assertRaises(ValueError):
            self.request([b"long"],limit=2)
        self.assertEqual(len(self.logs()),2)

    def test_limit_transient(self):
        with self.assertRaises(urllib.error.HTTPError):
            self.request([503,500,504])
        self.assertEqual(len(self.logs()),6)

    def test_reject_external_location(self):
        s=c.Session(self.dest,lambda *_:self.fail())
        try:
            for bad in ("https://example.org", "other", "search?query=x\n", "PMC/fullTextXML"):
                with self.assertRaises(ValueError):
                    s.obtain(bad,"query-1")
        finally:
            s.close()
        self.assertEqual(self.logs(),[])
