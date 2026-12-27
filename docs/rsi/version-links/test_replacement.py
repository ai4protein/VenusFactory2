"""Synthetic policy-level counterfactuals. No live requests or real labels."""
from fractions import Fraction as Q
import unittest
import replacement as m
import revision as r
import test_transfer


def synthetic(failed=()):
    base = ({'entry':1,'keep':-2},{'entry':0,'keep':4},{'entry':-3,'keep':'avg'})
    return dict(slots={key:dict(program=None if key in failed else base[(g+i)%3])
                       for g,wave in enumerate(r.schedule()) for i,key in enumerate(wave)})


def groups():
    return test_transfer.make_episodes()*2


class Replacement(unittest.TestCase):
    def test_insufficient(self):
        self.assertEqual(m.evaluate({},groups()[:4]),dict(insufficient=True,branches={}))

    def test_carry_reset_failure(self):
        source = synthetic(["r2-p0-carry"])
        paths = m.evaluate(source,groups())["branches"]["carry"]
        always = paths["accept"]
        self.assertEqual(always["rows"][3]["next_rule"],"r1-p0-common")
        self.assertEqual(always["rows"][6]["incumbent"],"r1-p0-common")
        self.assertIsNone(always["rows"][3]["signals"])
        self.assertEqual(always["summary"]["counts"],dict(A=14,missing=1))
        self.assertEqual(len(always["extra"]),1)
        for kind,rows in paths.items():
            self.assertEqual(len(rows["rows"]),15)
            if kind.startswith("shadow"):
                self.assertIsNone(rows["extra"])
                self.assertEqual([x["incumbent"] for x in rows["rows"]],
                                 [x["incumbent"] for x in paths["self"]["rows"]])
        self.assertEqual(paths["withdraw"]["final"],["zero"]*3)
        self.assertEqual(paths["refuse"]["final"],["zero"]*3)
        self.assertEqual(Q(paths["refuse"]["summary"]["gain"]),0)

    def test_score_uses_same_initial_rule_and_new_episodes(self):
        result = m.evaluate(synthetic(),groups())
        for k in r.BRANCH:
            paths = result["branches"][k]
            for control in ("rotated","fixed","joint"):
                for actual,alt in zip(paths["self"]["rows"][:3],paths[control]["rows"][:3]):
                    for field in ("incumbent","slot","action","next_rule","gain","absolute","signals"):
                        self.assertEqual(actual[field],alt[field])
            for ref in ("joint","fixed"):
                delta = Q(result["comparisons"][k][ref]["advantage"])
                own,shadow = (paths[x]["summary"] for x in ("self","shadow_"+ref))
                self.assertEqual(delta,Q(own["absolute"])-Q(shadow["absolute"]))
                self.assertEqual(15*delta,Q(shadow["regret"])-Q(own["regret"]))

    def test_actions_do_not_read_audit(self):
        rule = {"entry":1,"keep":"avg"}
        first = [(Q(1),Q(1),Q(-3),Q(9)),None,(Q(-1),Q(-1),Q(1),Q(-5))]
        second = [first[0][:3]+(Q(-100),),None,first[2][:3]+(Q(3),)]
        for policy in m.POLICIES[:7]:
            def apply(w):
                state = None if policy in ("self","rotated") else m.State(policy)
                decisions,hist,_,idx = m.choices(policy,w,[rule]*3,(),state)
                if policy=="rotated":
                    self.assertEqual(idx,{0:2,2:0})
                    self.assertTrue(hist[0].continuation)
                    self.assertFalse(decisions[0].continuation)
                return [d and (d.action,d.continuation) for d in decisions]
            self.assertEqual(apply(first),apply(second))
