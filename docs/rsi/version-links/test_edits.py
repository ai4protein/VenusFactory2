"""Analytic and synthetic checks for the learning rule and its opportunity bound."""
import math
import unittest

import edits
import ceilings as c


class Updater(unittest.TestCase):
    def test_prior_direction(self):
        w=(1/11,)*11
        a=(1.,)+(0.,)*10
        b=(0.,1.,1.)+(0.,)*8
        v=edits.update(edits.START,w,((a,b,True),))
        self.assertGreater(v[0],v[1])
        self.assertAlmostEqual(math.fsum(v),1.)
        self.assertEqual(edits.update(edits.START,w,()),w)
        with self.assertRaises(ValueError):
            edits.update(edits.START,w,((a,b,False),))

    def test_zero_mass_guard_and_bounded_arithmetic(self):
        identity='{"case":0,"edit":"avg"}'
        w=(.5,.5)+(0.,)*9
        self.assertEqual(edits.update(identity,w,((w,w,False),)),w)
        self.assertEqual(edits.update('{"case":1,"edit":-8}',w,((w,w,False),)),w)
        self.assertEqual(edits.compute(["ifpos",0,"unused",["mul",8,8]],{}),32)
        self.assertEqual(edits.compute(["div",1,1.e-7],{}),0)
        self.assertEqual(edits.compute(["div",1,-1.e-6],{}),-32)

    def test_grammar_rejects_future_information(self):
        for program in ['{"case":"w","edit":"avg"}','{"case":true,"edit":1}',
                        '{"case":1,"edit":"margin"}','{"case":1,"case":2,"edit":0}',
                        '{"case":["eval",1],"edit":3}','{"case":1,"edit":NaN}',
                        '{"case":1,"edit":'+ '["abs",'*8+'0'+']'*8+'}']:
            with self.assertRaises(ValueError):
                edits.parse(program)


class Retrieval(unittest.TestCase):
    def test_exact_and_unreachable(self):
        def pair(label, q, doc, year):
            return dict(q="query"+label,doc=label,query=q,tokens=doc,asof=f"{year}-01-01",
                        available=f"{year}-01-01",journal="v"+label,literal=True,fresh=True,year=year)
        pairs=[pair("b",["x"],["x"],2019),pair("a",["y"],["z"],2020),
               pair("c",["x","y"],["y"],2021)]
        all_rows=c.analyze(pairs)["groups"]
        self.assertEqual(all_rows["all"]["one_candidate"],1)
        self.assertEqual(all_rows["identical"]["size"],1)
        self.assertEqual(all_rows["all"]["outside"],1)
        self.assertEqual(all_rows["literal_fresh"],all_rows["all"])

    def test_tied_bound(self):
        rows=[]
        for i in range(3):
            lists={k:[] for k in c.METHODS}
            lists["bm25"]=[("x",1.)]
            lists["tfidf"]=[("y",1.),("z",.1)]
            row=dict(doc="xyz"[i],journal="same")
            rows.append((row,c.evaluate(row,lists,3)))
        info=c.group(rows)
        self.assertEqual(set(info["best"]),{"bm25","tfidf"})
        self.assertEqual(info["first_choice_room"],1)
        self.assertEqual(info["reranking_room"],2)
        self.assertEqual(info["methods"]["tfidf"]["rr_sum"],"3/2")
        self.assertFalse(c.group([])["threshold_possible"])
