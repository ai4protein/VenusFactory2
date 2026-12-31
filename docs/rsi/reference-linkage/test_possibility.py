import unittest
from fractions import Fraction as F

import possibility as v
from test_method_order import offers,questions
from test_journal_scores import endpoints

np=v.np


def design():
    rng=np.random.default_rng(7301)
    data={}
    for i,g in enumerate(v.GROUPS):
        a=rng.integers(-4,5,(34,12,2+i,4),dtype=np.int16)
        x=np.concatenate((a,-a.sum(axis=-1,keepdims=True).astype(np.int16)),axis=-1)
        t=np.zeros(x.shape[:3],dtype=np.int16)
        t[-1]=rng.integers(-29,30,t[-1].shape,dtype=np.int16)
        x[-1]=0
        data[g]=x,t
    return data


def upper(x,t):
    return sum(sum(max(0,int(y)) for y in a) for a in x.sum(axis=(1,2)))*v.SPAN+int(t.sum())*v.ONE


class Possibility(unittest.TestCase):
    def test_normalize(self):
        p=v.f.m.d.p.Polynomial.parse
        self.assertEqual(v.normalized(p("rank","900ab 50f")),v.normalized(p("rank","36ba 2f")))
        self.assertNotEqual(v.normalized(p("rank","-100f")),v.normalized(p("rank","100f")))

    def test_counts_after_evaluation(self):
        # Artificial questions only. Each row of one group is shared by all support histories.
        fst=v.f.m
        props=offers()
        ref=fst.d.Reference(questions(929,2))
        support=fst.d.Support(questions(28,2,7))
        z=fst.runs(0,props,ref,support)
        methods=v.library(props,ref)
        x,t=v.tally(0,props,ref,z,methods)
        held=v.f.score.Held(endpoints(),support.n)
        points=v.f.score.evaluate(props,0,ref,held,z)[2]
        raw={}
        for method in ref.fixed+tuple(u.rank for r in props.values() for u in r if u):
            raw[v.normalized(method)]=held.values(method)[:held.j]
        y=np.stack([raw[r] for r in methods])
        self.assertTrue(np.array_equal(points,x.astype(np.int64)@y+t[...,None].astype(np.int64)*v.ONE))
        self.assertTrue(np.all(points.max(axis=-1)<=v.amount(x,t)))
        self.assertTrue(np.all(points.sum(axis=1).max(axis=-1)<=v.amount(x.sum(axis=1),t.sum(axis=1))))

    def test_cancellation(self):
        sample=design()
        for x,k in sample.values():
            x[:,6:]=-x[:,:6]
            k.fill(0)
        z,d=v.observations(sample)
        self.assertTrue(all(not x[0] for x in z))
        self.assertGreater(d,0)
        self.assertTrue(np.all(v.bounds(sample,17)[1]==0))

    def test_draws(self):
        sample=design()
        vals=v.bounds(sample,31,7)
        self.assertTrue(np.array_equal(vals,v.bounds(sample,31,31)))
        rng=[np.random.default_rng(231201+i) for i in range(3)]
        for j in range(31):
            writers=rng[0].integers(12,size=12)
            expected=np.zeros((3,34),dtype=np.int64)
            for i,g in enumerate(v.GROUPS):
                x,k=sample[g]
                histories=rng[1+i].integers(2+i,size=2+i)
                for l,data in enumerate(((x[:,writers],k[:,writers]),(x[:,:,histories],k[:,:,histories]),
                                         (x[:,writers][:,:,histories],k[:,writers][:,:,histories]))):
                    for q in range(34):
                        expected[l,q]+=upper(*[a[q:q+1] for a in data])*(3-i)
            self.assertTrue(np.array_equal(expected,vals[:,j]))

    def test_omitted(self):
        data=design()
        results,den=v.observations(data)
        def maximum(a,b):
            return F(upper(a,b),v.UNIT*a.shape[1]*a.shape[2])
        for q in (2,33):
            m=[(x[q:q+1],y[q:q+1]) for x,y in data.values()]
            grouped=[maximum(*x) for x in m]
            w=[sum(maximum(*(np.delete(a,i,1) for a in t)) for t in m)/2 for i in range(12)]
            u=[(maximum(*(np.delete(a,i,2) for a in t))+grouped[1-j])/2
               for j,t in enumerate(m) for i in range(2+j)]
            point=sum(grouped)/2
            self.assertEqual((point*den).denominator,1)
            self.assertEqual(results[q],(point,grouped,[min(w),min(u),point]))
