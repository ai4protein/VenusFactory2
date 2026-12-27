"""Counterexamples separating the effects of the two feedback channels."""
from fractions import Fraction as Q
import json
import unittest

import credit as cr


def cases(rows):
    return tuple(tuple(map(Q,r)) if r else None for r in rows)


class Credit(unittest.TestCase):
    def test_counts_and_missing(self):
        self.assertEqual(list(cr.allocation([False]*4)),[(0,1,2,3)])
        mask = [False,True,True,True]
        donors = set(cr.allocation(mask))
        self.assertEqual(len(donors),6)
        self.assertTrue(all(p[0]==0 for p in donors))
        blank = (None,)*4
        data = [blank]*5
        a,k,h = cr.linked(data)
        result = cr.contrast(data,a,k,*cr.distribution(data,"pair",h))
        self.assertEqual(result["assignments"],1)
        self.assertEqual(result["advantage"],"0")
        self.assertEqual(result["mean_absolute"],"0")
        self.assertEqual(result["tied"],1)
        self.assertFalse(result["fragile"])

    def test_paired_outcomes_recompute_continuation(self):
        wave = cases([(1,1,-3,9),(-1,-1,1,5),None,None])
        vote = cr.trial(cr.State("joint"),wave)
        c = (Q(9),Q(5),None,None)
        self.assertEqual(cr.code(vote),("WR--","00--"))
        original = vote.finish(c)
        def alter(mode):
            return cr.advance(vote,c,(1,0,2,3),mode,original).history[0]
        pair,entry,terminal = map(alter,("pair","entry","terminal"))
        self.assertEqual(dict(pair.entry)[True],3)
        self.assertEqual(dict(entry.entry)[True],Q(1,2))
        self.assertEqual(entry.keep,original.history[0].keep)
        self.assertEqual(terminal.entry,original.history[0].entry)
        self.assertEqual(dict(terminal.keep)[False,True],9)
        with self.assertRaises(ValueError):
            cr.advance(vote,c,(0,2,1,3),"pair",original)

    def test_later_credit_can_mediate_the_terminal_effect(self):
        # The next wave has equal positive signals and a harmful terminal.
        # Reassigning c in the first wave changes the forced keep prediction,
        # then the value credited to that early signal in the second wave.
        one = cases([(1,1,1,9),(-1,-1,-1,-9),None,None])
        two = cases([(1,1,1,-19),None,None,None])
        three = cases([(1,1,1,1),None,None,None])
        waves = [one,two,three,(None,)*4,(None,)*4]
        a,k,anchors = cr.linked(waves)
        states = []
        for mode in ("direct","terminal"):
            cfg = cr.distribution(waves,mode,anchors)
            states.append(cr.contrast(waves,a,k,*cfg))
        self.assertGreater(states[0]["can_change"]["forced"],0)
        self.assertEqual(states[0]["can_change"]["entry"],0)
        self.assertGreater(states[1]["can_change"]["entry"],0)

    def test_reproducible_ledger(self):
        report = json.loads((cr.BASE/"credit.json").read_bytes())
        for arm in cr.ARMS:
            for mode,result in report["arms"][arm].items():
                self.assertLessEqual(abs(Q(result["advantage"])),Q(result["mean_absolute"]))
                self.assertEqual(result["assignments"],sum(t["count"] for t in result["traces"]))
                self.assertEqual(result["assignments"],sum(result[k] for k in ("worse","tied","better")))
                for k in ("without","path","generation"):
                    self.assertEqual(sum(map(Q,result[k]))/4,Q(result["advantage"]))
