"""Small, constructed program streams with known delayed comparisons."""
from fractions import Fraction as Q
import unittest

import restoration as r
import operator_rules as core


A = core.START
B = dict(A,update="light")
C = dict(A,update="strong")


class Examples:
    def __init__(self,actions="AAAAA"):
        self.calls,self.actions = [],actions

    def vote(self,parent,candidate,g,history):
        self.calls.append((parent,len(history)))
        action = self.actions[g]
        return action,history+(g,) if action!="F" else history

    def outcomes(self,program,index):
        amount = {40:-1,41:4,42:-1,43:1,44:-1,45:1}.get(index,0)
        score = Q(amount) if program==B else Q()
        return dict.fromkeys(r.FIELDS,score)


def paths(policy,mode,actions="AAAAA"):
    data = Examples(actions)
    proposals = [B,B,B,C,None if actions[-1]=="F" else A]
    rows,slots = [],{}
    current = A
    for k,candidate in enumerate(proposals):
        rows.append(dict(incumbent=current,slot=k,action=actions[k]))
        slots[k] = dict(program=candidate)
        if actions[k]=="A":
            current = candidate
    return data,r.simulate(data,rows,slots,policy,mode)


class Restore(unittest.TestCase):
    def test_active_parent_and_history(self):
        e,steps = paths("history","sequential")
        self.assertEqual(e.calls[:3],[(A,0),(A,1),(B,2)])
        self.assertTrue(steps[0]["restored"])
        self.assertFalse(steps[1]["restored"])
        self.assertFalse(steps[2]["installed"])
        self.assertEqual(steps[0]["benefit"]["title"]["regret"],"4")
        self.assertEqual(steps[1]["benefit"]["title"]["level"],"1")

    def test_same_parent_experiment(self):
        e,m = paths("history","matched")
        t,s = paths("never","sequential")
        self.assertEqual(e.calls,t.calls)
        self.assertNotEqual(m[0]["active"],s[0]["active"])
        self.assertEqual(m[1]["parent"],s[0]["active"])

    def test_controls(self):
        for policy in ("current","reversed","always"):
            e,m = paths(policy,"sequential")
            self.assertTrue(m[1]["restored"])
            self.assertEqual(e.calls[2],(A,2))

    def test_failed_or_not_installed(self):
        e,m = paths("always","sequential","RWAAF")
        self.assertTrue(m[0]["restore"])
        for i in (0,1,4):
            self.assertFalse(m[i]["restored"])
            self.assertFalse(m[i]["installed"])
        self.assertEqual([t[0] for t in e.calls],[A]*5)
        self.assertEqual(r.summary(m)["restored"],2)

    def test_future_vote_mismatch(self):
        with self.assertRaises(ValueError):
            r.simulate(Examples(),[dict(slot=0,incumbent=A,action="R")],
                       {0:dict(program=B)},"never","matched")


if __name__=="__main__":
    unittest.main()
