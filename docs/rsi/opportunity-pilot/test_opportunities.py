"""Design tests, including negative controls for synthetic decision sequences."""
from hashlib import sha256
import json
from unittest import TestCase

import numpy as np

import opportunities as o


class Coverage(TestCase):
    def test_assignment(self):
        groups, journals = o.layout(17)
        def ordered(label, indices):
            return sorted(indices, key=lambda i: sha256(f"17|opportunity-v1|{label}|{i}".encode()).digest())
        self.assertEqual(list(map(len,groups)),[3,3,2,2,2])
        self.assertEqual(sum(groups,[]),ordered("source", range(1,13)))
        self.assertEqual(journals.ravel().tolist(),ordered("journal", range(360)))
        bad = journals.copy()
        bad[0,0,0] = bad[-1,-1,-1]
        with self.assertRaisesRegex(ValueError,"nonexclusive"):
            o.collect({"blocks":[1]*360},bad,[[]]*5)

    def test_shared_and_failed_attempts(self):
        history = {}
        def record(slot,child,parent=1):
            return dict(slot=slot,parent=parent,child=child)
        for arm in o.e.ARMS:
            history["1-"+arm] = [{},record("z",2),record("a",2),record("b",None)]
            history["2-"+arm] = [{},record("d",2,3),record("c",2)]
        rounds, receipt = o.offers(history,[[1],[2]])
        self.assertEqual([r[0][0] for r in rounds],["a","d"])
        self.assertEqual(receipt,dict(attempts=5,excluded=dict(failed=["b"],duplicate=["z","c"]),
                                      valid=2,distinct_children=1,by_round=[1,1]))
        history["1-"+o.e.ARMS[-1]][1]["parent"] = 99
        with self.assertRaisesRegex(ValueError,"shared offer changed"):
            o.offers(history,[[1],[2]])

    def test_only_same_action_neighboring_rounds_in_same_sequence(self):
        def row(p,g,slot,act="R",sign=1):
            return p,g,1,slot,act,sign,o.m.mistake(act,(0,sign))
        result = o.summarize([row(1,1,"a"),row(1,1,"b"),row(1,3,"c"),row(2,2,"d"),
                              row(1,2,"e","W"),row(1,2,"f","R",0),row(2,1,"h","R",-1),
                              row(4,1,"a"),row(4,2,"e"),row(4,2,"d"),row(4,3,"c"),
                              row(1,4,"l","A",-1),row(1,5,"m","A",-1)])
        self.assertEqual(result["R"]["sequence_ids"],[4])
        self.assertEqual(result["R"]["repeated_pairs"],2)
        self.assertEqual(result["R"]["ties"],1)
        self.assertEqual(result["W"]["sequences"],0)
        self.assertEqual(result["A"]["sequence_ids"],[1])
        self.assertFalse(any(r["eligible"] for r in result.values()))

    def test_require_both_signs_in_six_sources(self):
        votes = [(p,g,p,f"{p}.{g}","W",1,True) for p in range(1,7) for g in (1,2)]
        extra = [(p,3,p,str(p),"W",-1,False) for p in range(1,7)]
        self.assertTrue(o.summarize(votes+extra)["W"]["eligible"])
        self.assertFalse(o.summarize(votes+extra[:-1])["W"]["eligible"])

    def test_both_predictors_equal_journal_weight(self):
        values = np.array([[12,4,4,8],[4,8,4,4]])
        self.assertEqual(o.e.journals(values/4.,[1,2,1]).mean(axis=0).tolist(),[2.,1.25,1.5])

    def test_recompute_from_locked_development_inputs(self):
        expected = json.loads((o.HERE/"exposure.json").read_bytes())
        self.assertEqual(o.measure(),expected)
        self.assertEqual(expected["offers"]["valid"]*12,expected["decisions"])
        self.assertEqual(sum(r["choices"] for r in expected["support"].values()),expected["decisions"])
