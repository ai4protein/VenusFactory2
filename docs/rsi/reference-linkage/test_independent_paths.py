import unittest
from copy import deepcopy

import independent_paths as r
import journal_scores as s
from test_method_order import offers,questions
from test_journal_scores import endpoints


class Numeric(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fit=s.d.Reference(questions(871,2))
        cls.fixed=tuple(p.encode() for p in cls.fit.fixed)
        cls.bank=questions(853,2,7)
        cls.held=endpoints(421)
        cls.props=offers()
        for arm in r.ARMS:
            cls.props[0,arm]=(s.d.p.INITIAL,*cls.props[0,arm][1:])
        cls.encoded={a:[x.export() if x else None for x in cls.props[0,a]] for a in r.ARMS}
        cls.data=r.Data(cls.held,cls.bank)
        cls.z=s.m.runs(0,cls.props,cls.fit,s.d.Support(cls.bank))
        cls.record=s.m.encode("classes",0,cls.z,"b"*64)

    def test_names(self):
        self.assertEqual(r.ORDER,list(s.m.t.KEYS))
        self.assertEqual(r.BASELINE,s.d.p.INITIAL.export())
        self.assertEqual(r.LAYOUT,s.m.t.slow.Step._fields)
        self.assertEqual(r.METHODS,s.d.FIXED)

    def test_vectors(self):
        held=s.Held(self.held,2)
        _,series,z,_,rows=s.evaluate(self.props,0,self.fit,held,self.z)
        values=list(r.block_data(self.data,self.record,"classes",0,"b"*64,self.encoded,self.fixed))
        self.assertEqual(len(values),6)
        for (v,states),original in zip(values,series,strict=True):
            self.assertEqual(v.keys(),original.keys())
            for k in original:
                self.assertEqual(v[k],original[k].tolist())
        self.assertEqual(len(states),len(rows))
        for row in rows:
            trace,u,missing=states[row[:3]]
            self.assertEqual(tuple(row[4:18]),trace)
            self.assertEqual(tuple(row[18:21]),tuple("" if v is None else v for v in u))
            self.assertEqual(row[3]=="failed",missing)

    def test_boundaries(self):
        for k in ("shape","layout","order","plan","block","pool","sha256"):
            bad=deepcopy(self.record)
            bad["series"][0][k]=[] if k in ("layout","order") else None
            with self.assertRaises(ValueError):
                next(r.series(bad,"classes",0,2,"b"*64))
        v=next(r.series(self.record,"classes",0,2,"b"*64))
        rows=v["matched","native",5,"aligned"][0]
        obj=self.encoded["matched"]
        for i in (0,1,2,3,4,5,6,7,8,9,10,11,12,13):
            new=deepcopy(rows)
            q=list(new[0])
            q[i]=1500
            new[0]=tuple(q)
            with self.assertRaises(ValueError):
                r.check_path(new,"native",5,"aligned",0,0,obj,
                             tuple(x["rank"] for x in r.family(obj)),self.data)

    def test_largest_and_ties(self):
        x=[1000000]*12
        q=[10,[x]*12]
        self.assertEqual(r.grade("999aa 999bb 999cc 999dd 999ee 999ff 999gg 999hh 999ii 999kk",q),11)
        self.assertEqual(r.grade("1",q),11)
        for invalid in ("1aab","4q","enter()", "1.3"):
            with self.assertRaises(ValueError):
                r.grade(invalid,q)
