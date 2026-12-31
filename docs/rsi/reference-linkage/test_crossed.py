from fractions import Fraction as F
import unittest

import crossed as c

np=c.np


def cases():
    r=np.random.default_rng(111)
    return {g:r.integers(-4*c.SCALE,4*c.SCALE+1,(34,12,j+2,j+3),dtype=np.int64)
            for j,g in enumerate(c.GROUPS)}


class Crossed(unittest.TestCase):
    def test_individual_draws(self):
        z=cases()
        x,denom=c.resample(z,19,4)
        ref=[np.random.default_rng(c.SEED+k) for k in range(5)]
        for i in range(19):
            w=ref[0].integers(12,size=12)
            values=[[] for _ in c.NAMES]
            for k,g in enumerate(c.GROUPS):
                a=z[g]
                h=ref[1+k].integers(2+k,size=2+k)
                j=ref[3+k].integers(3+k,size=3+k)
                trials=(a[:,w],a[:,:,h],a[:,:,:,j],a[:,w][:,:,:,j],a[:,w][:,:,h][:,:,:,j])
                for index,t in enumerate(trials):
                    values[index].append(t.sum(axis=(1,2,3))*int(denom//(2*c.SCALE*12*(2+k)*(3+k))))
            for p,row in enumerate(values):
                self.assertTrue(np.array_equal(sum(row),x[p,:,i]))
        self.assertTrue(np.array_equal(x,c.resample(z,19,19)[0]))

    def test_omissions(self):
        data=cases()
        k=2
        a,b=(data[g][k] for g in c.GROUPS)
        def mean(z):
            return F(int(z.sum()),z.size*c.SCALE)
        value,groups,out=c.locations(data,k)
        self.assertEqual(value,(mean(a)+mean(b))/2)
        self.assertEqual(groups,[mean(a),mean(b)])
        self.assertEqual(out[0],min((mean(np.delete(a,j,0))+mean(np.delete(b,j,0)))/2 for j in range(12)))
        for axis in (1,2):
            self.assertEqual(out[axis],min((mean(np.delete(left,q,axis))+mean(right))/2
                                for left,right in ((a,b),(b,a)) for q in range(left.shape[axis])))

    def test_constant(self):
        values=cases()
        for v in values.values():
            v.fill(c.SCALE)
        x,d=c.resample(values,11,4)
        self.assertTrue(np.all(x==d))
        values[c.GROUPS[0]].fill(-c.SCALE)
        self.assertFalse(np.any(c.resample(values,10,10)[0]))

    def test_criteria(self):
        ok=[1,1]
        self.assertTrue(c.criteria(F(5,1000),ok,ok,ok,5))
        self.assertFalse(c.criteria(F(49,10000),ok,ok,ok,5))
        for k in range(3):
            v=[ok,ok,ok]
            v[k]=[0,1]
            self.assertFalse(c.criteria(F(1,10),*v,0))

    def test_shape_and_cutoffs(self):
        arrays=cases()
        a,b=c.GROUPS
        with self.assertRaises(ValueError):
            c.dimensions({a:arrays[a],b:arrays[b][:,:,:1]})
        y=np.broadcast_to(np.arange(c.DRAWS-1,-1,-1,dtype=np.int64),
                          (len(c.NAMES),34,c.DRAWS)).copy()
        self.assertTrue(np.all(c.intervals(y)==np.asarray(c.LIMITS)))
