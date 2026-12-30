import json
from pathlib import Path
import tempfile
import unittest
import urllib.error
from urllib.parse import parse_qs,urlsplit

import abstracts as m


class ArticleRoster(unittest.TestCase):
    def test_study_namespace(self):
        import importlib.util
        target=Path(importlib.util.find_spec("test_frame").origin).resolve()
        self.assertEqual(target,m.HERE/"test_frame.py")

    def test_endpoint(self):
        req=urlsplit(m.request(2))
        self.assertEqual(req.hostname,"eutils.ncbi.nlm.nih.gov")
        args=parse_qs(req.query)
        self.assertIn("02/28[crdt]",args["term"][0])
        self.assertEqual(args["db"],["pubmed"])
        self.assertEqual(args["retmax"],["9999"])
        for bad in (0,12,False,True,"1"):
            with self.assertRaises(ValueError):
                m.request(bad)

    def test_validation(self):
        row=dict(count="2",idlist=["21","3"])
        def run(**overrides):
            return m.ids(m.pack(dict(esearchresult=row|overrides)))
        self.assertEqual(run(),["3","21"])
        for changes in (dict(count=1),dict(idlist=["3","3"]),dict(idlist=["01","2"]),
                        dict(warninglist={"a":"b"}),dict(idlist=list(map(str,range(1,10000))),count=9999)):
            with self.assertRaises(ValueError):
                run(**changes)

    def test_rosters(self):
        data={k:[str(k)] for k in m.MONTHS}
        pins=[m.sha(m.pack({i:data[i] for i in group})) for group in m.GROUPS]
        keys,summary=m.reconcile(data,pins)
        self.assertEqual(len(keys),11)
        self.assertTrue(summary["complete"])
        data[3]=["100"]
        _,summary=m.reconcile(data,pins)
        self.assertEqual([z["same"] for z in summary["periods"]],[True,False,True])
        data[4]=["11"]
        with self.assertRaises(ValueError):
            m.reconcile(data,pins)

    def attempts(self,sequence):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d).resolve()/"attempts"
            items=iter(sequence)
            def test(url,limit):
                self.assertEqual((url,limit),(m.request(7),m.LIMIT))
                v=next(items)
                if type(v) is int:
                    raise urllib.error.HTTPError(url,v,"",{},None)
                return v
            s=m.c.Session(p,test,lambda _:None)
            try:
                m.fetch(s,7)
            except urllib.error.HTTPError:
                pass
            finally:
                s.close()
            return [json.loads(x)["event"] for x in p.read_bytes().splitlines()]

    def test_http(self):
        for v in (403,404,429):
            self.assertEqual(self.attempts([v,b"{}"]),["start","failed"])
        self.assertEqual(self.attempts([503,502,b"{}"]),["start","failed"]*2+["start","received"])
        self.assertEqual(self.attempts([500]*4),["start","failed"]*3)
