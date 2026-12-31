import unittest
from copy import deepcopy

import author_overlap as a
from test_panels import inputs


class Overlap(unittest.TestCase):
    def test_flags(self):
        schedule,support=inputs("support")
        _,held=inputs("endpoint")
        roster=[dict(slot=k,history=False) for k in sorted({*support,*held})]
        stats={}
        for g,row in schedule.items():
            roster[row["held"][0][0]]["history"]=True
            roster[row["histories"][0]["delay"][0][0]]["history"]=True
            roster[row["histories"][2]["audit"][0][0]]["history"]=True
            stats[g]=dict(histories=3,evaluation=3,held_prior=1,held_contexts=9,audit_prior=1,delay_prior=1)
        data=a.coverage(schedule,roster,dict(strata=stats))
        for g,d in data.items():
            self.assertEqual(d["journal"],[1,0,0])
            self.assertEqual(d["delay"],[1,0,0])
            self.assertEqual(d["audit"],[0,0,1])
            self.assertEqual(d["history"],[1,0,1])
            self.assertEqual(d["donor_delay"],[0,0,1])
            for k in d:
                x=deepcopy(d)
                x[k][0]+=1
                with self.assertRaises(ValueError):
                    a.validate(x,stats[g])
