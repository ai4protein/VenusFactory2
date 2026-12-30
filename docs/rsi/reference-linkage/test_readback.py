from collections import Counter
from fractions import Fraction as F
import unittest

import crossed
import independent_tables as table
import interval_check as check
import readback
from test_crossed import cases

np=check.np


class IndependentReport(unittest.TestCase):
    def test_integer_sampling(self):
        data=cases()
        raw,d=check.totals(*(data[g] for g in check.TOPICS),rows=127)
        target,n=crossed.resample(data,draws=127,chunk=22)
        self.assertEqual(d,n)
        self.assertTrue(np.array_equal(raw.transpose(0,2,1),target))
        y=np.broadcast_to(np.arange(49999,-1,-1,dtype=np.int64).reshape(1,-1,1),(5,50000,34)).copy()
        self.assertTrue(np.array_equal(check.limits(y)[0,:,9],check.INDICES))

    def test_all_equations(self):
        estimands=crossed.original.design()
        rng=np.random.default_rng(31234)
        table_data={(a,k,g):rng.integers(0,1000000,(12,3),dtype=np.int64)
                    for c in estimands for w,a,k,g in c.terms}
        # Explicit expressions use some exactly cancelling shared terms.
        for key in ("judge","judge_empty","draft","native"):
            for arm in readback.ARMS:
                for step in range(6):
                    table_data.setdefault((arm,key,step),rng.integers(0,1000000,(12,3),dtype=np.int64))
        ref=[c.raw(table_data).ravel() for c in estimands]
        flat={k:v.ravel().tolist() for k,v in table_data.items()}
        for i in range(36):
            observed=table.contrasts(flat,i)
            self.assertEqual(list(observed),[c.name for c in estimands])
            self.assertEqual(list(observed.values()),[int(v[i]) for v in ref])

    def test_omissions(self):
        for z in cases().values():
            x=z[0]
            t=table.omit(x.tolist())
            for i,values in enumerate(t):
                for k,v in enumerate(values):
                    observed=np.delete(x,k,axis=i)
                    self.assertEqual(v,F(int(observed.sum()),observed.size*table.SCALE))

    def test_reject_partial_rows(self):
        self.assertEqual(readback.tab(b"a,b\n1,2\n"),[dict(a="1",b="2")])
        for blob in (b"a,a\n1,2\n",b"a,b\n1\n",b"a,b\n1,2,3\n"):
            with self.assertRaises(ValueError):
                readback.tab(blob)

    def test_opportunity(self):
        trace=[0]*14
        trace[5:8]=[2,1,0]
        trace[8]=1
        row=Counter()
        table.count(row,trace,[10,7,None],False)
        self.assertEqual(row["harm_total"],3)
        self.assertEqual(row["disjoint_errors"],1)
        trace[8]=0
        row=Counter()
        table.count(row,trace,[7,7,None],False)
        self.assertEqual(row["optimal_ties"],1)
        self.assertEqual(row["tied_winner_chosen"],1)
        self.assertEqual(row["below"],0)
