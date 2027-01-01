import random
from datetime import date,timedelta
import unittest
import date_capacity as h


def generate(m=650):
    origin=date(2012,1,1)
    return [(origin+timedelta(days=i),origin+timedelta(days=i+11))for i in range(m)]


class Order(unittest.TestCase):
    def test_strict_cutoff(self):
        rows=generate()
        data=h.plan(rows)
        h.confirm(rows,data)
        k=data["cuts"][-1]
        self.assertEqual([r["count"] for r in data["cuts"]],[120,40,40,40,40])
        self.assertEqual(k["later_starts"],359)
        self.assertEqual(k["outstanding"],11)
        self.assertEqual(data["lag_days"],[11,11,11])

    def test_equal_dates(self):
        left,right=generate()[0]
        rows=[(left,right)]*650
        data=h.plan(rows)
        h.confirm(rows,data)
        self.assertEqual([r["count"] for r in data["cuts"]],[650,0,0,0,0])
        self.assertEqual(data["best"]["later_starts"],0)
        self.assertEqual(data["first"]["on_tied_days"],650)

    def test_leakage(self):
        a,b=generate()[0]
        rows=[(a,b)]*280 + [(b,b+timedelta(days=5))]*200
        details=h.plan(rows)
        h.confirm(rows,details)
        self.assertEqual(details["cuts"][-1]["later_starts"],0)
        self.assertEqual(details["cuts"][-1]["outstanding"],200)

    def test_case_order(self):
        r=random.Random(48)
        for count in [280,327,613,650,709]:
            rows=[(a,b+timedelta(days=r.randrange(80)))for a,b in generate(count)]
            data=h.plan(rows)
            h.confirm(rows,data)
            r.shuffle(rows)
            self.assertEqual(data,h.plan(rows))

    def test_wrong_direction(self):
        a,b=generate()[0]
        for u in ([(a,a)],[(b,a)],[(0,2)]):
            with self.assertRaises(AssertionError):h.plan(generate()+u)
        with self.assertRaises(AssertionError):h.plan(generate(279))
