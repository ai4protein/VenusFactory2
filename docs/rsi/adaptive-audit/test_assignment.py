from copy import deepcopy
import unittest

import capacity
import assignment as a
from test_capacity import group

FAILS = (ValueError, AssertionError, RuntimeError)


def cases():
    return [dict(papers=n, requested=k, counts=dict(teach={"n": k}, test={"n": 0}))
            for n in (36, 24) for k in (120, 100, 80, 60, 40)]


class AllocationTests(unittest.TestCase):
    def test_priority(self):
        x = cases()
        with self.assertRaises(ValueError):
            a.choose(x)
        x[0]["counts"]["test"]["n"] = 143
        x[4]["counts"]["test"]["n"] = 250
        self.assertEqual(a.choose(x), (0, "exploratory"))
        x[7]["counts"]["test"]["n"] = 154
        self.assertEqual(a.choose(x), (7, "primary"))
        x[3]["counts"]["test"]["n"] = 144
        self.assertEqual(a.choose(x), (3, "primary"))
        x[3]["counts"]["teach"]["n"] = 59
        self.assertEqual(a.choose(x), (7, "primary"))
        with self.assertRaises(FAILS):
            a.choose(x[::-1])

    def test_panels(self):
        rows = [group("a"+str(i), i*36, 36, 0) for i in range(10)]
        rows += [group("b"+str(i), 400+i*36, 0, 36, i%2==1) for i in range(5)]
        for n in (36, 24):
            f, _ = capacity.sample(rows, n, 10)
            y = a.place(f)
            a.check_rows(y, 10, 5, n)
            self.assertEqual(a.place(capacity.sample(rows[::-1], n, 10)[0]), y)
            self.assertEqual(sum(v["prior"] for v in y), 2)
            for key, bad in (("stage", "wave1"), ("first", True), ("last", 2015),
                             ("panels", y[1]["panels"]), ("prior", 0),
                             ("split", [2014, 2013])):
                z = deepcopy(y)
                z[0][key] = bad
                with self.assertRaises(FAILS):
                    a.check_rows(z, 10, 5, n)

    def test_invalid_metadata(self):
        with self.assertRaises(FAILS):
            a.check_rows([], 5, 1, 36)
        with self.assertRaises(FAILS):
            a.check_rows([], 0, 0, 35)


if __name__ == "__main__":
    unittest.main()
