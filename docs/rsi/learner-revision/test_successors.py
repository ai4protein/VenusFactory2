"""Tests for fixed parent scoring and its independent implementation."""
from fractions import Fraction as Q
import unittest

import audit_successors as audit
import successors as sx
from successors import core, op


def panel():
    tasks = {}
    for p,arm in op.PATHS:
        if p==2:
            continue
        path = [dict(slot=op.slot(i+1,p,arm),offers=None if o is None else list(map(str,o)))
                for i,o in enumerate(([1,0,1,-2],[2,0,-4,2],None,[-1,0,2,4],[1,0,5,-3]))]
        tasks[f"{p}-{arm}"] = path,{m:list(map(Q,(1,-3,0,4,-2))) for m in sx.ALL}
    return tasks


class Comparison(unittest.TestCase):
    def test_other(self):
        audit.self_test()

    def test_failed_and_shared(self):
        result = sx.judge_on(core.START,panel(),False,audit)
        self.assertEqual(set(result["actions"].values()),{"AWFRA"})
        s = result["scores"]
        self.assertEqual([Q(s[k]) for k in "RWAF"],[Q(1,5),Q(1,5),Q(2,5),Q(1,5)])
        self.assertEqual(Q(s["regret"]),(Q(1)+2+3+Q(3,2))/5)
        self.assertEqual(Q(s["gain"]),Q(-3,10))
        self.assertEqual(Q(s["title_value"]),Q(-1,5))
        self.assertEqual(Q(s["both_harmful"]),Q(2,5))
        self.assertEqual(Q(s["adjusted_missed"]),Q(4,5))

    def test_cannot_see_audit(self):
        path = panel()["0-linked"][0]
        base = list(sx.votes(core.START,path,False))
        path[0]["offers"][-1] = "100"
        path[1]["offers"][2] = "100"
        obs = list(sx.votes(core.START,path,False))
        self.assertEqual(base[0].action,obs[0].action)
        self.assertEqual(base[1].tried,obs[1].tried)
        self.assertNotEqual(base[1].action,obs[1].action)

    def test_past_and_reset(self):
        rule = dict(core.START,entry=["add","u",["mul","n","avg"]])
        path = panel()["0-linked"][0]
        path[0]["offers"][-1] = "-100"
        a = list(sx.votes(rule,path,False))
        b = list(sx.votes(rule,path,True))
        self.assertEqual(a[0],b[0])
        self.assertNotEqual(a[1].tried,b[1].tried)
        sx.judge_on(rule,panel(),False,audit)

    def test_account_for_delivery(self):
        with self.assertRaises(ValueError):
            sx.contribution(None,dict(both=Q(1)))
        t = panel()
        t["0-linked"][0][1]["slot"] = t["0-linked"][0][0]["slot"]
        with self.assertRaises(ValueError):
            sx.judge_on(core.START,t,False)

    def test_no_donors_from_own_sequence(self):
        stats = {k:{m:{"gain":str(i)} for m in core.MODELS} for i,k in enumerate("ab")}
        p = dict(submitted=list("abbbbb"),installed=list("aaaaaa"))
        paths = {f"{i}-{arm}":[{}]*5 for i,arm in op.PATHS}
        read = dict(paths=dict.fromkeys(paths,p),stats=stats)
        for i in op.SEQS:
            result = sx.challenges(read,paths,i)
            self.assertEqual(len(result),6)
            for name,(_,rows) in result.items():
                self.assertNotEqual(int(name[0]),i)
                self.assertEqual(rows["both"],[Q(1)]*5)


if __name__=="__main__":
    unittest.main()
