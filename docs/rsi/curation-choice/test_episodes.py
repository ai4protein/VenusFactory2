import math
from pathlib import Path
import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory

import corpus
from corpus import Record,fit,predict,features,unique,allocate,judgments
from episodes import assess,costs,methods,first


class Source(unittest.TestCase):
    def test_only_fields(self):
        with patch.dict(corpus.EXPECTED,i_test=1,a_train=1):
            text = "<ENTRY>\n<PMID> 4 </PMID><SOURCE>masked</SOURCE><TITLE>Title</TITLE>" \
                   "<CURATION_RELEVANCE>hidden</CURATION_RELEVANCE><ABSTRACT>Article</ABSTRACT></ENTRY>"
            item = Record("4","","Title","Article")
            self.assertEqual([item],corpus.records("i_test",text))
            self.assertEqual([Record("4","outlet","Title","Article")],
                             corpus.records("a_train","4\t\toutlet\t2020\tTitle\tArticle\n"))
            with self.assertRaises(ValueError):
                corpus.records("i_test",text.replace("<TITLE>","<TITLE>extra</TITLE><TITLE>"))

    def test_label_binding(self):
        items=[Record("24","","",""),Record("63","","","")]
        self.assertEqual(judgments("63 1\n24 0",items),{"24":0,"63":1})
        self.assertEqual(judgments("63 P\n24 N",items,True),{"24":0,"63":1})
        for raw in ("63 1","63 0\n63 1","64 0\n24 1","63 P\n24 N","24 2\n63 0"):
            with self.assertRaises(ValueError):
                judgments(raw,items)

    def test_alias_removal_on_both_sides(self):
        rows = [Record(str(i),"",f"title {i}",f"example {i}") for i in range(6)]
        conflicts = [Record("1","","other","unseen"),Record("6","","TITLE.. 3","new"),
                     Record("7","","stuff","example / 4"),Record("8","","?","entry")]
        kept,stats = unique(dict(one=rows,two=conflicts))
        self.assertEqual([r.pid for r in kept["one"]],["0","2","5"])
        self.assertFalse(kept["two"])
        self.assertEqual(stats["two"]["excluded"],dict(id=1,title=1,abstract=1,empty=1))

    def test_presence_model(self):
        v = [Record(str(i),"","Hello HELLO","HELLO red" if i<5 else "World") for i in range(10)]
        model = fit([(r,int(i<5)) for i,r in enumerate(v)])
        self.assertEqual(len(model),4)
        self.assertEqual(features(v[0]),[(0,"hello"),(1,"hello"),(1,"red")])
        self.assertAlmostEqual(model[1,"red"],math.log(6))
        self.assertEqual(predict(model,[(1,"red")]),667)
        self.assertEqual(predict(model,[(1,"world")]),53)
        self.assertEqual(predict(model,[]),250)
        self.assertNotIn((1,"red"),fit([(r,int(i<5)) for i,r in enumerate(v) if i]))

    def test_eligibility_blind_to_names_and_order(self):
        def make(n,start,size):
            return [Record(str(100000*start+100*i+j),str(i),"","")
                    for i in range(n) for j in range(size)]
        resources=dict(a_dev=make(24,1,37),a_test=make(64,2,14),i_test=make(8,3,61))
        waves,test,cap=allocate(resources)
        self.assertEqual([len(g) for g in waves],[6]*4)
        self.assertTrue(cap["capacity"])
        self.assertEqual(len(test["act"]),40)
        self.assertEqual(len(test["ias"]),40)
        self.assertTrue(all(int(r.journal)>=24 for g in test["act"] for p in g for r in p))
        self.assertEqual((waves,test,cap),allocate({k:v[::-1] for k,v in resources.items()}))
        resources["i_test"]=resources["i_test"][:479]
        self.assertFalse(allocate(resources)[2]["capacity"])

    def test_half_up_and_nonoverlap(self):
        s = [[0,0,0,0],[1,0,0,0],[1,0,0,0],[0,1000,0,0]]
        b = [[0,1000,500,1]]*8
        self.assertEqual(costs(s+b),[[1,250000,0],[1000000,0,250000]])
        self.assertEqual(first([2,2,2]),0)
        for bad in (s+b[:-1],s+b+[[1]*4],s+b[:-1]+[[0,True,500,0]],s+b[:-1]+[[0,0,0,-1]]):
            with self.assertRaises(ValueError):
                costs(bad)

    def test_no_feedback_is_not_a_pass(self):
        wave = [[[[500,500,500,0]]*12]*3]*6
        d=assess([wave]*4)
        self.assertFalse(d["passed"])
        self.assertEqual(d["totals"]["decisions"],72)
        self.assertFalse(d["checks"]["changes"])
        self.assertEqual(len(methods()),64)

    def test_exclusive_creation(self):
        with TemporaryDirectory() as root:
            path=Path(root)/"out"
            corpus.save(path,[1,2,3])
            with self.assertRaises(FileExistsError):
                corpus.save(path,[])
            self.assertEqual(corpus.value(path),[1,2,3])
