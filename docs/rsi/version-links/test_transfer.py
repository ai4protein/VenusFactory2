"""Agreement, timing, outcome and denominator checks for development transfer."""
from fractions import Fraction as Q
import unittest

import exposure
import revision as r
import transfer as t


def make_episodes():
    return tuple(tuple(tuple(tuple(Q((e+g*i+i*j+g+j*3)%11-5,10)
                                     for j in range(4)) for i in range(4))
                             for g in range(1,6)) for e in range(3))


def make_histories():
    return {f"{p}-{k}":[dict(installed=dict(entry="last" if g%2 else 0,keep=p-1))
                        for g in range(1,6)]
            for p in range(3) for k in r.BRANCH}


class Transfer(unittest.TestCase):
    def test_fixed_reproduction(self):
        episodes = make_episodes()
        for ep in episodes:
            rows,meta = t.revised(r.ZERO,ep,False)
            self.assertEqual(meta,dict(changed=0,across=0))
            self.assertEqual(rows,t.historical("fixed",ep))
            self.assertEqual(rows,t.revised(r.ZERO,ep,True)[0])
            self.assertEqual(t.summary(t.historical("refuse",ep))["mean"],"0")
            def average(i):
                return sum(offer[i] for w in ep[1:] for offer in w)/16
            self.assertEqual(Q(t.summary(t.historical("accept",ep))["mean"]),(average(2)+average(3))/2)
            self.assertEqual(Q(t.summary(t.historical("withdraw",ep))["mean"]),average(2)/2)

    def test_matched_start_and_resets(self):
        histories = make_histories()
        eps = make_episodes()
        stats = t.evaluate(histories,eps)
        self.assertFalse(stats["encouraging"])
        for panel in stats["episodes"]:
            arms = panel["policies"]
            self.assertEqual(len(arms),60)
            self.assertEqual(len(panel["switches"]),12)
            for x in panel["switches"].values():
                self.assertEqual(x["payoff"],x["entry_nonzero"]+x["keep_nonzero"])
            initial = {v["actions"][:4] for k,v in arms.items() if k not in ("refuse","withdraw","accept")}
            self.assertEqual(initial,{arms["fixed"]["actions"][:4]})
            for name,flag in (("refuse","R"),("withdraw","W"),("accept","A")):
                self.assertEqual(arms[name]["actions"],flag*20)
            for p in range(3):
                for g in (1,3,5):
                    start = f"{p}-carry-r{g}"
                    matched = arms[start+"-matched"]
                    self.assertEqual(matched,arms[f"{p}-reset-r{g}-matched"])
                    self.assertEqual(matched["actions"][:4],arms["fixed"]["actions"][:4])
        self.assertEqual(stats["episodes"][1],t.evaluate(histories,eps[1:2])["episodes"][0])
        self.assertFalse(t.evaluate(histories,())["encouraging"])

    def test_mechanism(self):
        def item(enter,keep):
            return exposure.Outcome(True,enter,keep,Q(-1),Q(2))
        history = [item(False,True)]*4
        x = history+[item(True,True),item(True,False),item(False,False)]
        y = history+[item(False,False),item(True,True),item(False,True)]
        m = t.mechanism(x,y)
        self.assertEqual((m["entry"],m["keep"],m["forced"]),(1,1,3))
        self.assertEqual(m["sums"],dict(entry="1/2",keep="-1"))
