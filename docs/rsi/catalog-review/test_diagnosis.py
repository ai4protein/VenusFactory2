"""Tests use only generated count blocks."""
from fractions import Fraction as Q
from itertools import product
from unittest import TestCase

import campaign
import diagnosis as d
import procedure as p
import sample
from test_protocol import block, schedule


class Attribution(TestCase):
    def test_disjoint_regret(self):
        for t,z,a,b in product(map(Q,range(-2,3)),map(Q,range(-2,3)),range(2),range(2)):
            gain,bound,loss = d.decompose(t,z,a,b)
            self.assertEqual(gain,a*(t+b*z)/2)
            self.assertTrue(all(v>=0 for v in loss.values()))
            self.assertEqual(bound,max(0,t/2,(t+z)/2))
            self.assertEqual(gain+sum(loss.values()),bound)
            if not a:
                self.assertFalse(loss["bad_rollback"] or loss["bad_retention"])
            if t==-1 and z==2 and a and not b:
                self.assertEqual(loss["bad_rollback"],1)
                self.assertEqual(loss["bad_entry"],0)

    def test_outcomes(self):
        pos = dict(sign=1,changed=1)
        neg = dict(sign=-1,changed=1)
        tie = dict(sign=0,changed=0)
        self.assertEqual(d.classify("reject",tie,pos,False,False),"missed_change")
        self.assertEqual(d.classify("revert",neg,pos,True,True),"harmful_return")
        self.assertEqual(d.classify("revise",neg,pos,False,False),"harmful_change")
        self.assertEqual(d.classify("reject",tie,tie,True,True),"unavailable")
        self.assertEqual(d.classify("reject",tie,tie,True,False),"repeat")

    def test_chain(self):
        series, _, ledger, *_ = schedule(True)
        data = block(sample.TEST,4)
        test = p.panel(data)
        profiles = {}
        for arm in p.ARMS:
            profiles[arm] = []
            for g in range(4):
                n, gain, a, r = 0, Q(0), 0, 0
                for i in range(3):
                    rule = (series[i,arm].receipts[g-1].approved if g else
                            (p.CUMULATIVE if i!=1 else p.NEVER))
                    for group in p.votes(rule,test):
                        for v,case in zip(group,test.targets,strict=True):
                            gain += p.returns(v,case)[0]
                            n += 1
                            a += v.entry
                            r += v.entry and not v.keep
                profiles[arm].append(dict(warm=dict(enter=a,rollback=r,gain=d.milli(gain,n))))
        report = d.analyse(data,campaign.projection(series),ledger,dict(profiles=profiles))
        for arm in p.ARMS:
            self.assertEqual(len(report[arm]["transitions"]),9)
            self.assertGreaterEqual(report[arm]["labels"]["unavailable"],3)
            self.assertEqual(report[arm]["generations"][0]["counts"]["n"],36)
