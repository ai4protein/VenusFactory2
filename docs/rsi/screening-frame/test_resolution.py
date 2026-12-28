from fractions import Fraction as Q
from unittest import TestCase

from resolution import required_wins, sparse, first_sufficient, evaluate
from precision import plan


class TestResolution(TestCase):
    def test_exact(self):
        self.assertEqual(required_wins(), 8)
        self.assertEqual(sparse(7, 1), 0)
        self.assertEqual(sparse(8, 2), Q(1,25)**8)
        self.assertTrue(Q(7999,10000) < sparse(510,1) < Q(4,5) < sparse(511,1))
        self.assertEqual([first_sufficient(k) for k in (1,2,4,8)], [511,255,127,63])

    def test_alternative_method(self):
        for k in (1,2,4,8):
            # Count sequences of 50 equally likely symbols, capping successes at 8.
            counts = [1]+[0]*8
            for n in range(520):
                if n % 10 == 0 or n in (63,127,255,511):
                    self.assertEqual(sparse(n,k), Q(counts[-1],50**n))
                updated = [0]*9
                for j, previous in enumerate(counts):
                    updated[j] += previous*(50-k)
                    updated[min(8,j+1)] += previous*k
                counts = updated

    def test_grid(self):
        result = evaluate(dict(regular=plan([192]*600), strict=plan([])))
        self.assertEqual([v["gaussian"] for v in result.values()], [547,268,129,59])
        self.assertEqual([sum(v["feasible"].values()) for v in result.values()], [1,2,3,3])
        self.assertEqual(result["24"]["variance"], "49/2500")
        for row in result.values():
            self.assertTrue(row["reaches"]["regular"])
            self.assertFalse(row["reaches"]["strict"])
            self.assertEqual(row["power"]["strict"],0)

    def test_bad_quota(self):
        for args in ((-1,1),(0,0),(True,2),(42,9),(0,1.0)):
            with self.assertRaises(ValueError):
                sparse(*args)
