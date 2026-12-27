import unittest
from itertools import product
import selector as s


def observation(n):
    return [[1,0,0,.2],[1+n,0,0,.2+n*.1]]


def demo():
    return [[observation(k) for k in v] for v in product((-1,0,1),repeat=4)]


class Check(unittest.TestCase):
    def test_parser(self):
        for bad in ("","-1ooo","+004oo"," +00ooo","+00!oo","-99t()","-99zzz",
                    "-99ooU","-01ooo  +02uoo","-99soo\n"," ".join(["-03ooo"]*13),None):
            with self.assertRaises(ValueError):
                s.parse(bad)
        r=s.parse("+02cuo")
        self.assertEqual(len(r),83)
        self.assertEqual(r,s.parse(r))

    def test_features(self):
        f=s.features([observation(0),observation(1)],1,0)
        self.assertEqual(set(f),set(s.VOCAB))
        self.assertEqual((f["u"],f["p"],f["c"],f["r"],f["s"],f["b"]),(-1,1,-1,1,2,1))
        self.assertEqual(f["e"],0)
        self.assertEqual(s.choose(s.parse("-01cuo +02bro"),f),1)
        self.assertEqual(s.choose(s.parse("-02cuo +02bro"),f),0)

    def test_no_lookahead(self):
        rule=s.parse("+05uoo +01pto")
        for row in demo():
            for i in (1,2,3):
                a=list(s.events(row,rule,0))[:i]
                b=list(s.events(row[:i]+[observation(-1)]*(4-i),rule,0))[:i]
                self.assertEqual(a,b)

    def test_rotation_preserves_past(self):
        a=demo()
        for rule in ("+01uoo","+01poo","-01roo","+01coo"):
            p=s.parse(rule)
            m,tmp=s.evaluate(a,p)
            mm,other=s.evaluate(a,p,rotated=True)
            self.assertEqual([x[:6] for x in tmp],[x[:6] for x in other])
            self.assertNotEqual(tmp,other)
            self.assertEqual(len(s.feedback(a,p,True)),len(s.feedback(a,p,False)))
            for k,o,t,z,act,b,q,d in other:
                self.assertEqual(q,s.points(a[(k+40)%81][t][z]))

    def test_action(self):
        data=[[observation(x) for x in [1,-1,0,-1]]]*2
        r=s.parse("+01uoo")
        _,cases=s.evaluate(data,r)
        self.assertEqual([v[4] for v in cases[:3]],["install","rollback","reject"])
        self.assertEqual([v[7] for v in cases[:3]],[-1,0,1])
        _,forced=s.evaluate(data,r,forced=True)
        self.assertEqual([v[4] for v in forced],["rollback","retain"]*2)

    def test_all_scores(self):
        import verify,mechanism,contextlib,io
        with contextlib.redirect_stdout(io.StringIO()):
            verify.verify()
            mechanism.main()

    def test_limits(self):
        from verify import decode
        for bad in ([0,0,0,-1],[100,0,0,0],[1,False,0,0],[1,1,1,20]):
            with self.assertRaises(ValueError):
                decode([bad]*12)

    def test_resource_totals(self):
        import json
        from pathlib import Path
        from verify import NAMES
        rows=json.loads(Path("resource_counts.json").read_bytes())
        self.assertEqual(set(rows),set(NAMES))
        self.assertEqual(sum(v["input_tokens"] for v in rows.values()),103947)
        self.assertEqual(sum(v["output_tokens"] for v in rows.values()),13706)
        self.assertTrue(all(v["total_tokens"]==v["input_tokens"]+v["output_tokens"] for v in rows.values()))
        self.assertTrue(all(v["valid"] for v in rows.values()))
        for g in range(1,4):
            self.assertEqual(rows[f"g{g}_linked"]["input_tokens"],rows[f"g{g}_rotated"]["input_tokens"])

    def test_sign(self):
        import json
        from pathlib import Path
        from verify import decode
        rules=json.loads(Path("coefficients.json").read_bytes())
        first,last=[decode(rules["g"+g+"_linked"]) for g in "23"]
        for c,l,p,r in product(range(-4,5),range(-1,2),[-1,1],(0,1)):
            v=dict(u=0,c=c,l=l,p=p,o=1,r=r,t=1)
            self.assertEqual(s.choose(first,v),int(p<0))
            self.assertEqual(s.choose(last,v),int(p>0))
