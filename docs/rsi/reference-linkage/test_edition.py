import json
from pathlib import Path
import tempfile
import unittest
import urllib.error

import edition as e
import object_source as o
from test_admission import paper


class VersionedXML(unittest.TestCase):
    def test_no_overlap(self):
        rows=[paper(i,"classes" if i%2 else "proteomics")|dict(cluster=str(i)) for i in range(1,11)]
        rows[0]["cluster"]=rows[1]["cluster"]
        rows[2]["i"]=rows[3]["i"]
        selected=e.select(rows,[rows[3]],2)
        self.assertEqual(selected,e.select(rows[::-1],[rows[3]],2))
        self.assertTrue({r["cluster"] for r in selected}.isdisjoint(["1","2","3","4"]))
        with self.assertRaises(ValueError):
            e.select(rows,[rows[3]],5)

    def test_edition(self):
        self.assertEqual(o.address(dict(c="PMC1020")),o.OFFICIAL+"PMC1020.1/PMC1020.1.xml")
        for val in ("PMC1020.1","PMC1020.2","PMC1020/","PMC1020?","../PMC1020"):
            with self.assertRaises(ValueError):
                o.address(dict(c=val))
        for addr in (o.OFFICIAL+"PMC1020.1/PMC1021.1.xml","http://invalid",o.OFFICIAL+"file"):
            with self.assertRaises(ValueError):
                o.read_xml(addr,o.LIMIT)

    def request(self,items):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp).resolve()/"test"
            source=iter(items)
            def test(url,limit):
                self.assertEqual(url,o.OFFICIAL+"PMC1020.1/PMC1020.1.xml")
                self.assertEqual(limit,o.LIMIT)
                value=next(source)
                if isinstance(value,int):
                    raise urllib.error.HTTPError(url,value,"","",None)
                return value
            s=e.c.Session(path,test,lambda _:None)
            try:
                status,data=o.get(s,dict(c="PMC1020"),"edition-2")
            finally:
                s.close()
            seq=iter(map(json.loads,path.read_bytes().splitlines()))
            self.assertEqual(o.recover(seq,"edition-2"),(status,o.sha(data) if data else None))
            self.assertIsNone(next(seq,None))
            return status

    def test_http(self):
        self.assertEqual(self.request([404]),"missing")
        self.assertEqual(self.request([500]*3),"unavailable")
        self.assertEqual(self.request([503,504,b"data"]),"received")
        self.assertEqual(self.request([b"x"*(o.LIMIT+1)]),"oversize")
        for code in (301,401,403,429):
            with self.assertRaises(urllib.error.HTTPError):
                self.request([code,b"data"])

    def test_no_replay_of_denial(self):
        for code in (302,429,403):
            values=[dict(event="start",slot="x",attempt=1),
                    dict(event="failed",slot="x",attempt=1,http=code)]
            with self.assertRaises(ValueError):
                o.recover(iter(values),"x")
