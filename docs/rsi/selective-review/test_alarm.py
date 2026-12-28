from fractions import Fraction as Q
from itertools import product
from random import Random
import unittest
from types import SimpleNamespace

import alarm


class Alarm(unittest.TestCase):
    def test_bounds_exact(self):
        for lists in (({0,1},{2,3}), ({0,1},{0,2}), ({0,1},{0,1})):
            for pair in alarm.PAIRS:
                for obs in product(range(2), repeat=2):
                    alternatives = []
                    for unknown in product(range(2), repeat=6):
                        order = iter(unknown)
                        y = [obs[pair.index(i)] if i in pair else next(order) for i in range(8)]
                        a,b = (sum(y[i] for i in selected) for selected in lists)
                        alternatives.append(a-b)
                    self.assertEqual(alarm.bounds(lists, pair, obs), (min(alternatives), max(alternatives)))

    def test_complete_mass_and_allocation(self):
        read = SimpleNamespace(request=SimpleNamespace(pair=(0,1), weights=[1]*8))
        single = ({0,2}, {1,2})
        same = ({0,1}, {0,1})
        double = ({0,1}, {2,3})
        result = alarm.coverage([single,single], [read,read])
        self.assertEqual(result["complete_mass"], round(1000000/784))
        self.assertEqual(result["complete"], 1)
        for a,b,impossible,flexible in ((same,same,0,0), (single,same,0,0),
                                         (double,same,1,1), (double,single,1,0)):
            row = alarm.coverage([a,b], [read,read])
            self.assertEqual((row["impossible"],row["reallocatable"]), (impossible,flexible))

    def test_nonnegative_rectification_bias(self):
        # Identical truth in all rows, distinct lists. Labels cannot favor a switch.
        # There are 6 positive pairs out of 28 and another 6 negative pairs.
        p = alarm.law(({0,1},{0,2}), [1]*8, [1]*8)
        mean, probability, bias = alarm.exact(p,p)
        self.assertEqual(mean,0)
        self.assertEqual(probability,Q(6*6+2*6*16,28*28))
        self.assertEqual(bias,Q(2*6*6+2*6*16,28*28))
        same = alarm.law(({0,1},{0,1}), [1]*8, [1]*8)
        self.assertEqual(alarm.exact(same,same),(0,0,0))

    def test_exact_enumeration(self):
        rnd = Random(343)
        views = [({1,4},{2,4}),({6,2},{5,3})]
        def pool(pair):
            t = [rnd.randint(1,16) for _ in range(8)]
            y = [rnd.randrange(2) for _ in range(8)]
            return [[b] * 7 for b in y], SimpleNamespace(
                labels=tuple(y[i] for i in pair), request=SimpleNamespace(pair=pair, weights=t))
        for _ in range(12):
            rows, readings = zip(pool((0,1)), pool((2,3)))
            total = sum(sum(r[i][6] for i in a) - sum(r[i][6] for i in b)
                        for r, (a,b) in zip(rows,views))
            result = alarm.measure(rows, views, readings, total, True)
            self.assertGreaterEqual(result["excess"], 0)
            self.assertLessEqual(result["alarm_mass"], alarm.SCALE)
            self.assertLessEqual(result["certain"]+result["unresolved"],1)
