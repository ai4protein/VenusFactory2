"""Boundaries, decisions and exchangeability in the fixed development check."""
from fractions import Fraction as Q
import json
import unittest

import refit as f
import revision_probe as r


class Refits(unittest.TestCase):
    def test_disjoint(self):
        base, groups = f.allocate()
        keys = list(base)+[k for source,targets in groups for k in source+targets]
        self.assertEqual(sorted(keys),list(range(360)))
        self.assertEqual((len(base),len(groups)),(60,50))
        self.assertTrue(all(len(source)==len(targets)==3 for source,targets in groups))

    def test_mask(self):
        half = ((0,0),(9,2),(-7,1))
        x = f.features(half,half)
        self.assertEqual(x[0],(0,0,0))
        self.assertEqual(x[1],(2,Q(1,3),2))
        self.assertEqual(x[2],(-2,Q(1,3),-2))
        self.assertEqual(f.refit(f.LOCAL,x),(0,5000,-5000))

    def test_no_future_effect(self):
        data = f.load()
        first = f.journals(data,"title")[0][0]
        data["statistics"]["title"][0][2:] = [[[0,0]]*3]*6
        other = f.journals(data,"title")[0][0]
        self.assertEqual(first.inputs,other.inputs)
        self.assertEqual(f.refit(f.POOLED,first.inputs),f.refit(f.POOLED,other.inputs))
        self.assertNotEqual(first.tests,other.tests)

    def test_ties(self):
        aligned = tuple((Q(x,20000),Q(),Q()) for x in (1,3,-5))
        self.assertEqual(f.refit((f.MICRO,0,0),aligned),(0,2,-2))
        self.assertEqual(f.value((5000,),((1,0),)),1)
        self.assertEqual(f.value((5000,),((-1,0),)),-1)
        self.assertEqual(f.value((4999,),((-1,0),)),0)

    def test_prior_only(self):
        self.assertEqual(f.solve([Q()]*12,Q(1,100),f.LOCAL),f.LOCAL)
        with self.assertRaises(ValueError):
            f.solve([Q()]*12,Q(),f.LOCAL)

    def test_solution(self):
        stat = [Q(3),Q(-2),Q(1,4),Q(1),Q(),Q(),Q(),Q(3),Q(),Q(),Q(),Q(1)]
        self.assertEqual(f.solve(stat,Q(1),f.ZERO),(1000000,-500000,125000))
        stat[4] = Q(1)
        with self.assertRaises(ValueError):
            f.solve(stat,Q(1),f.ZERO)

    def test_controls(self):
        bank = f.journals(f.load(),"adjusted")
        self.assertEqual(len(f.matched(bank[0],bank[1])),len(bank[0])*len(bank[1]))
        self.assertEqual(len(f.matched(bank[0])),len(bank[0]))
        identical = (bank[0][0],)*3
        self.assertEqual(f.moments(f.matched(identical)),f.moments(f.matched(identical,identical)))
        self.assertEqual(f.score(f.ZERO,f.matched(bank[1])),(0,0,0))

    def test_equal_journal_weight(self):
        bank = f.journals(f.load(),"adjusted")
        pair = bank[:2]
        self.assertEqual(f.aggregate(pair,(0,1)),f.aggregate((pair[0]*2,pair[1]),(0,1)))
        self.assertEqual(f.aggregate(pair,(0,1),1),f.aggregate((pair[0]*2,pair[1]),(0,1),1))

    def test_stage_visibility(self):
        for c in (Q(-100),Q(),Q(100)):
            self.assertEqual(r.vote(Q(),Q(4),c)["action"],"R")
            self.assertEqual(r.vote(Q(1),Q(-1),c)["action"],"W")
            self.assertEqual(r.vote(Q(1),Q(),c)["action"],"A")
        self.assertEqual(r.vote(Q(2),Q(-3),Q(6))["gain"],"-3/2")
        self.assertEqual(r.vote(Q(2),Q(-3),Q(6))["best"],"3/2")

    def test_source_separation(self):
        bank = f.journals(f.load(),"title")
        source,targets = f.allocate()[1][0]
        previous = r.group(bank,source,targets,f.LOCAL)
        alternative = list(bank)
        alternative[targets[0]] = bank[source[0]]
        after = r.group(tuple(alternative),source,targets,f.LOCAL)
        for key in r.SCHEMES:
            self.assertEqual(after["arms"][key]["weights"],previous["arms"][key]["weights"])
        with self.assertRaises(ValueError):
            r.group(bank,source,source,f.LOCAL)

    def test_aggregation(self):
        out = json.loads(f.read(f.HERE/"refits.json"))
        for item in out["models"].values():
            result = r.report(item["groups"])
            self.assertEqual(result,item["summary"])
            self.assertEqual(result["estimates"]["unchanged"]["gain"],"0")
            self.assertEqual(result["estimates"]["unchanged"]["actions"],{"R":150})
            self.assertTrue(all(len({tuple(w) for w in g["first"]})==3 for g in item["groups"]))
            short = item["groups"][:-1]
            with self.assertRaises(ValueError):
                r.report(short)
