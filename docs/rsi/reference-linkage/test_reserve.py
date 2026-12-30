import unittest
import urllib.error
from unittest.mock import Mock

import reserve as r
import trial_format as t


def one(i,k,p):
    return dict(i=str(i),c=f"PMC{i}",stratum=p,cluster=str(k))


def response(code):
    # Session.obtain closes HTTP errors before propagating them to its caller.
    failure=urllib.error.HTTPError("example",code,"error",{},None)
    failure.close()
    return failure


def receipt(codes):
    for i,code in enumerate(codes):
        fields=dict(slot="x",attempt=i+1)
        yield dict(event="start",**fields)
        if code==200:
            yield dict(event="received",sha256="a"*64,bytes=10,**fields)
        else:
            yield dict(event="failed",http=code,**fields)


class CheckReservation(unittest.TestCase):
    def test_joint(self):
        a,b=r.GROUPS
        series=[one(10,1,a),one(20,2,b),one(30,3,a),one(40,3,b),one(50,4,a)]
        selected,stats=r.choose(series,1)
        self.assertEqual(stats[b]["available"],1)
        self.assertEqual(stats[a]["available"],2)
        self.assertEqual(selected,r.choose(list(reversed(series)),1)[0])
        self.assertNotIn("3",[v["cluster"] for v in selected])
        with self.assertRaises(ValueError):
            r.choose(series,2)

    def test_address(self):
        self.assertEqual(r.address(dict(c="PMC2387")),"PMC2387/fullTextXML")
        for k in ("../bad","1234","PMC0089","PMC27?"):
            with self.assertRaises(ValueError):
                r.address(dict(c=k))

    def test_receipt(self):
        self.assertEqual(t.delivery(receipt([502,503,200]),"x"),("received","a"*64))
        self.assertEqual(t.delivery(receipt([404]),"x"),("missing",None))
        self.assertEqual(t.delivery(receipt([500,502,504]),"x"),("unavailable",None))
        for code in (403,401,429,302):
            with self.assertRaises(ValueError):
                t.delivery(receipt([code,200]),"x")

    def test_stopping(self):
        c=Mock()
        for code in (403,429,301):
            c.obtain.side_effect=response(code)
            with self.assertRaises(urllib.error.HTTPError):
                t.download(c,dict(c="PMC23"),"x")
        for err in (TimeoutError(),response(502)):
            c.obtain.side_effect=err
            self.assertEqual(t.download(c,dict(c="PMC23"),"x"),("unavailable",None))

    def test_capacity(self):
        cases=[dict(state="parsed",titles=20,contexts=8),dict(state="serial"),
               dict(state="parsed",titles=30,contexts=24)]
        result=t.summarize([dict(result=v) for v in cases])
        self.assertEqual(result["requested"],3)
        self.assertEqual(result["contexts"]["8"],2)
        self.assertEqual(result["joint"]["24"]["8"],1)
        self.assertEqual(result["joint"]["12"]["29"],0)
