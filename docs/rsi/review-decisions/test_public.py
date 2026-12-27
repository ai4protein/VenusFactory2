from collections import Counter
import unittest

import planning
import rebuild_pool as public


class Tests(unittest.TestCase):
    def test_union(self):
        self.assertEqual(public.extra(Counter({"1":93333,"2":191364,"3":259460})),"3")
        self.assertEqual(public.extra(Counter(included=93333, excluded=191364, additional=259460)), "additional")
        for data in [dict(included=191364, excluded=93333, additional=259460),
                     {"1":93333,"2":191364,"3":259459}, {"":93333,"a":191364,"b":259460}]:
            with self.assertRaises(ValueError):
                public.extra(data)

    def test_normalization(self):
        self.assertEqual(public.clean(" A_B (gamma)  B. "), "a b gamma b")
        self.assertEqual(public.clean("a _1-23  P53"), "a 1 23 p53")

    def test_closure(self):
        q = dict(a="a",b="b",c="c",d="c",e="e",f="f")
        pubs = dict(a={1},b={1,2},c={2,3},d={4},e={5},f={5})
        counts, bounds = public.connected(sorted(q),q,pubs)
        self.assertEqual(counts,dict(components=2,largest=4,shared_families=5,shared_titles=3))
        self.assertEqual(bounds,dict(with_shared_papers=2,maximum_if_split=2))

    def test_limits(self):
        cases=list(planning.grid())
        self.assertEqual(len(cases),4)
        self.assertAlmostEqual(cases[1]["upper_se"],0.419612,places=6)
        self.assertAlmostEqual(cases[3]["upper_se"],0.401948,places=6)
        self.assertEqual(cases[3]["upper_se"],2*cases[2]["upper_se"])

    def test_units(self):
        self.assertEqual(planning.standard_error(16,4,4,0,0),1)
        self.assertEqual(planning.standard_error(16,4,0,2,0),1)
        self.assertEqual(planning.standard_error(16,4,0,0,8),1)
        self.assertAlmostEqual(planning.standard_error(16,4,4,2,8)**2,3)
        with self.assertRaises(ValueError):
            planning.standard_error(0,9,1,1,1)

    def test_topic_sets(self):
        self.assertEqual(len(public.prior()),90)


if __name__=="__main__":
    unittest.main()
