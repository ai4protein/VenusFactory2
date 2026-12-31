from copy import deepcopy
import unittest

import verify_possibility as check


class CeilingAudit(unittest.TestCase):
    def test_constants(self):
        self.assertEqual(check.decode_rank([]),"0")
        self.assertEqual(check.decode_rank([["b",1],["e",-2]]),"1b -2e")
        for values in ([["b",2],["e",-4]],[["b",1],["b",1]],[["m",0]]):
            with self.assertRaises(ValueError):
                check.decode_rank(values)

    def test_reconstruct(self):
        zeros=[[[0,0] for _ in range(12)] for _ in range(34)]
        zeros[24][2][1]=-3
        spec=dict(known=zeros,shape=[34,12,2,2],nonzero=[[0,3,0,0,-2],[0,3,0,1,2]])
        scores=[[2,1],[1,4]]
        x=check.recompute(spec,scores,2)
        self.assertEqual(x[0][3][0],[-2,6])
        self.assertEqual(x[24][2][1],[-3*check.ONE]*2)
        for edit in ([0,3,0,0,2],[0,3,0,1,1],[0,3,0,2,2],[34,3,0,1,2]):
            changed=deepcopy(spec)
            changed["nonzero"][-1]=edit
            with self.assertRaises(ValueError):
                check.recompute(changed,scores,2)

    def test_checks_signs(self):
        raw=dict(contrast="dummy",family="group",minimum=0)
        benchmark=dict(raw,estimate=[0,1],strata=[[0,1]]*2,minimum_after_omission=[[0,1]]*3,
                       interval_units={str(k):[-2,0,1] for k in range(5)},passes=False)
        upper=dict(raw,pooled=[0,1],strata=[[0,1]]*2,omission_minima=[[0,1]]*3,
                   lower_bound_ceiling={str(k):0 for k in range(5)},possible=False)
        summary=dict(denominator=100,contrasts=[benchmark]*34)
        info=dict(ceilings=dict(comparisons=[upper]*34,lower_units=100,order=list(check.TOPICS)))
        self.assertEqual(len(check.ceiling(info,summary)),34)
        for field,wrong in (("passes",True),("estimate",[1,1000]),("strata",[[1,1],[0,1]]),
                            ("interval_units",{str(k):[1,2,3] for k in range(5)})):
            bad=deepcopy(summary)
            bad["contrasts"][0][field]=wrong
            with self.assertRaises(ValueError):
                check.ceiling(info,bad)
