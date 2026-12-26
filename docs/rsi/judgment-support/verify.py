"""Read-only numerical replay. No need for source articles or model calls."""
from pathlib import Path
import json
import unittest

import bridge
import exact
import order
import static_sign


HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE / (name + ".json")).read_bytes())


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel = read("corrected")["panel"]
        cls.offers = read("offers")
        cls.output = read("bridge")

    def test_projection(self):
        source = HERE.parent / "feedback-operator" / "decisions.json"
        if not source.exists():
            self.skipTest("requires previous proposal ledger")
        histories = json.loads(source.read_bytes())["histories"]
        self.assertEqual(len(self.offers), 48)
        for k, (a,b) in self.offers.items():
            p,g=k.split("-")
            source_row = histories[p][int(g)-1]
            self.assertEqual(a, source_row["before"])
            self.assertEqual(b, source_row["proposal"] or a)

    def test_pilot_versions(self):
        for name in ["pilot","corrected"]:
            data=read(name)
            for k,v in data["panel"].items():
                self.assertAlmostEqual(sum(v)/600/10**12, data["brier"][k])
            self.assertEqual(exact.analyze(data["panel"]),data["full"])
            selected={k:v for k,v in data["panel"].items() if k!="prior"}
            self.assertEqual(exact.analyze(selected),data["restricted"])
            self.assertTrue(data["restricted"]["coverage"])
            self.assertTrue(data["restricted"]["predictive"])

    def test_tie_correction(self):
        old = read("pilot")["panel"]
        for k,v in self.panel.items():
            n=sum(x!=y for x,y in zip(old[k],v,strict=True))
            self.assertEqual(n,4 if k=="knn1" else 0)

    def test_interpretation(self):
        s=static_sign.run(self.panel)
        self.assertEqual(s,read("static_sign"))
        self.assertEqual(s["restricted"]["actions"].get("rollback",0),0)
        self.assertEqual(s["restricted"]["actions"]["different"],0)
        self.assertEqual(len(s["restricted"]["orders"]),1)
        self.assertEqual(s["full"]["actions"]["different"],5)

    def test_bridge(self):
        self.assertEqual(json.loads(json.dumps(bridge.run())), self.output)
        self.assertEqual(self.output["support"]["rollback"]["-1"]["n"],11)
        self.assertFalse(self.output["pass_support"])

    def test_fold_isolation(self):
        held=[0,1,2]
        before, first=bridge.cases(self.panel,held)
        replacement={k:v[:] for k,v in self.panel.items()}
        replacement["nb1"][1]+=10**12
        replacement["nb1"][2]+=10**12
        after, last=bridge.cases(replacement,held)
        self.assertEqual(before,after)
        self.assertEqual(len(before),17*56)
        self.assertEqual(first[1],last[1])
        self.assertEqual(first[2],last[2])
        self.assertNotEqual(first[0],last[0])
        self.assertEqual([v[:2] for v in first[0]],[v[:2] for v in last[0]])

    def test_action_and_cost(self):
        identity={b:[0,100,1000,1,0,1] for b in bridge.BRANCHES}
        cost=bridge.assessor([])
        self.assertEqual(cost(identity,[(0,0,1,2)]),3)
        self.assertEqual(cost(identity,[(0,1,-1,2)]),2)
        self.assertEqual(cost(identity,[(0,1,2,-1)]),1)
        self.assertEqual(bridge.payoff("rollback",1,-1,5),5)
        self.assertEqual(bridge.payoff("reject",0,1,-10),-9)
        self.assertEqual(bridge.payoff("accept",1,1,5),-5)

    def test_order(self):
        data=order.analyze(self.output["triples"])
        self.assertEqual(data,read("order"))
        self.assertEqual(data["123"]["support"],self.output["support"])
        for row in data.values():
            self.assertFalse(row["pass_support"])
            n=sum(v["n"] for by_sign in row["support"].values() for v in by_sign.values())
            self.assertEqual(n,288)

    def test_input_digest(self):
        with self.assertRaises(ValueError):
            bridge.payload("offers.json","0"*64)


if __name__=="__main__":
    unittest.main()
