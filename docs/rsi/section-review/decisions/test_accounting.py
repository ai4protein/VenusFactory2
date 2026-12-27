import unittest
from copy import deepcopy
import accounting as a
import authored
from test_gate import journal
from portable import transform,compress


class Resources(unittest.TestCase):
    def test_locators(self):
        for i in range(3):
            self.assertEqual(authored.prompt(i),authored.prompt(i+3))
        q=authored.locator("65 35 10 90 50 0")
        self.assertEqual(authored.predict(((19,40),(33,40)),q),(0,(.5,.5)))
        docs=((((65,100),),(1,)),(((5,100),),(0,)))
        self.assertEqual(authored.score(docs,[q,None]),[[2,1,20000000000],[1,2,1000000000000]])
        with self.assertRaises(ValueError):
            authored.locator("95 35 10 90 50 0")

    def test_missing_cost(self):
        def request(k):
            return dict(case=k,status="invalid_expression" if "-g0" in k else "valid",seconds=1,
                        observed_model=False,observed_effort=False,cost_usd=None,
                        usage=dict.fromkeys(a.COUNTERS,None),reconnections=0)
        def panel(n):
            return dict(groups=list(range(n)),sums=transform([journal((1,1,1))]*n,compress))
        items=[request("author-"+str(i+1)) for i in range(6)]+[request("line-"+str(i+1)+"-g0") for i in range(3)]
        v=[65,35,10,90,50,0]
        info=dict(panels=[panel(n) for n in (15,15,15,40)],locators=[[v,v]]*6,revisions=items[6:])
        ledger=dict(requests=items,model="gpt-6.3-astra",effort="ultra",
                    matching=dict(training=1,test=1,shared=1,shared_pairs=1,identical_within_pair=6),
                    totals=dict(authors=a.pooled(items[:6]),shared=a.pooled(items[6:]),
                                all=a.pooled(items),linked=a.pooled([]),rotated=a.pooled([])))
        checked=a.audit(info,ledger)
        self.assertIsNone(checked["all"]["cost_usd"])
        self.assertIsNone(checked["all"]["total_tokens"])
        self.assertEqual(checked["rotated"]["calls"],0)
        for field in ("calls","total_tokens","cost_usd"):
            broken=deepcopy(ledger)
            broken["totals"]["all"][field]=1
            with self.assertRaises(ValueError):
                a.audit(info,broken)
