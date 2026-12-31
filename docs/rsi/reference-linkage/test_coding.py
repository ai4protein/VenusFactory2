import copy
import json
import unittest

import coding as c
from test_reading import sample,review


class Encoding(unittest.TestCase):
    def test_projection(self):
        meta,body=c.summary(review(),sample())
        self.assertEqual(len(meta["links"]),16)
        self.assertEqual(len(body["titles"]),17)
        self.assertEqual(c.summary(review(),sample()),(meta,body))
        self.assertFalse(any(s in json.dumps((meta,body)) for s in ("Inventory","inventory","report",
                                                                     "north","label","Office")))
        self.assertEqual(body["titles"][0],body["titles"][1])
        self.assertNotIn("links",body)
        self.assertNotIn("titles",meta)

    def test_bijection(self):
        art=c.reading.read_article(review(),sample())
        art["references"][0]["words"]=["records","record","entries","entry","records"]
        art["references"][1]["words"]=["author","archive","inventory"]
        _,data=c.project(art)
        a,b,k,v,g=data["titles"][0]
        self.assertNotEqual(a,b)
        self.assertEqual(a,g)
        self.assertEqual(data["groups"][a][0],data["groups"][b][0])
        self.assertEqual(data["groups"][k][0],data["groups"][v][0])
        self.assertTrue(set(data["groups"][a][1])&set(data["groups"][b][1]))

    def test_bounds(self):
        meta,body=c.summary(review(),sample())
        for path in ("title","identity","repeat","tag","root","oversize","missing"):
            m,d=copy.deepcopy((meta,body))
            if path=="title":
                d["titles"][0][0]="untokenized"
            elif path=="identity":
                m["refs"][0]["numbers"]=["2"]
            elif path=="repeat":
                m["links"][1][1]=m["links"][0][1]
            elif path=="tag":
                m["source"]["keys"]=["missing"]
            elif path=="root":
                d["groups"][0][0]=100000
            elif path=="oversize":
                d["contexts"][0][0]=[0]*27
            else:
                d["groups"][0][1]=[]
            with self.assertRaises(ValueError):
                c.validate(m,d)

    def test_ineligible(self):
        meta,body=c.summary(review(7),sample())
        self.assertIsNone(body)
        c.validate_meta(meta)
        self.assertEqual(c.numbers(["abc","123","00123","0","n/a"]),["123"])
        with self.assertRaises(ValueError):
            c.validate_meta(dict(state="failed",secret=True))
