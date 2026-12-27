"""Only artificial signed returns. No production state or service calls."""
from dataclasses import FrozenInstanceError
import unittest
from unittest.mock import patch

from agent.scientist.evidence_lab import matched_votes as m


class Votes(unittest.TestCase):
    def setUp(self):
        self.rules = {key:dict(edit=0,trial=a,keep=b) for key,(a,b) in
                      zip(("reject","withdraw","accept"),((0,0),(1,0),(1,1)))}

    def test_terminal_flip_cannot_change_votes(self):
        row = m.vote("unit",self.rules,(0,0),(10,10))
        positive = m.release([row],{"unit":(2,2)})["unit"]
        negative = m.release([row],{"unit":(-3,-3)})["unit"]
        self.assertEqual([v["action"] for v in positive.values()],list("RWA"))
        self.assertEqual([v["action"] for v in negative.values()],list("RWA"))
        self.assertEqual([v["wrong"] for v in positive.values()],[True,True,False])
        self.assertEqual([v["wrong"] for v in negative.values()],[False,False,True])
        self.assertEqual([v["regret"] for v in positive.values()],[24,4,0])
        self.assertEqual([v["regret"] for v in negative.values()],[20,0,6])

    def test_refusal_never_calls_continuation(self):
        with patch.object(m.salience,"retain",side_effect=AssertionError):
            row = m.vote("x",{"p":self.rules["reject"]},[0,1],[2,3])
        self.assertEqual(row.votes,(("p","R"),))

    def test_zero_and_policy_regret_are_separate(self):
        row = m.vote("unit",self.rules,[0,0],[-4,-2])
        result = m.release([row],{"unit":[1,-1]})["unit"]
        self.assertFalse(any(v["wrong"] for v in result.values()))
        self.assertEqual(result["withdraw"]["regret"],6)
        self.assertEqual(result["accept"]["regret"],6)
        self.assertEqual(result["reject"]["regret"],0)

    def test_immutable_and_distinct(self):
        a = [1,2]
        row = m.vote("t",self.rules,a,[0,0])
        a[0] = 12
        self.rules.clear()
        self.assertEqual(row.a,(1,2))
        self.assertEqual(len(row.votes),3)
        with self.assertRaises(FrozenInstanceError):
            row.votes = ()
        for bad in ([],[("a","A")],(("a","bad"),),(("a","A"),("a","W"))):
            with self.assertRaises(ValueError):
                m.Ballot("key",(0,0),(1,1),bad)

    def test_integer_contract(self):
        for x in ([1],(True,0),(0.,1),[0,0,0],[-10**11,0]):
            with self.assertRaises(ValueError):
                m.vote("x",self.rules,x,[1,1])
            with self.assertRaises(ValueError):
                m.mistake("R",x)

    def test_identity_and_missing_votes(self):
        x = m.vote("a",self.rules,[0,0],[0,0])
        y = m.vote("b",{"accept":self.rules["accept"]},[0,0],[0,0])
        for rows,data in (([x,x],{"a":[0,0]}),([x,y],{"a":[0,0],"b":[1,1]}),
                          ([x],{"b":[0,0]}),([x],{}),([],{})):
            with self.assertRaises(ValueError):
                m.release(rows,data)

    def test_two_period_return_includes_trial_cost(self):
        row = m.vote("t",self.rules,(-6,5),(-30,-40))
        outcome = m.release([row],{"t":(10,20)})["t"]
        self.assertTrue(outcome["reject"]["wrong"])
        self.assertEqual(outcome["reject"]["regret"],0)
        self.assertFalse(outcome["accept"]["wrong"])
        self.assertEqual(outcome["accept"]["regret"],40)


if __name__=="__main__":
    unittest.main()
