"""Counterfactual, timing and exact-rank checks on synthetic data."""
from copy import deepcopy
import unittest

import rank_data as d
import reference_walk as walk

np, p = d.np, d.p


def questions(seed, n, width=12):
    rng = np.random.default_rng(seed)
    rows = []
    for _ in range(n):
        v = {}
        for name, k in (("held", 12), ("audit", width), ("delay", 5)):
            x = rng.integers(0, d.SCALE, size=(k, 12, 12), dtype=np.int64)
            x[np.arange(k)[:, None], x.argmax(axis=1), np.arange(12)] = d.SCALE
            y = rng.integers(0, 12, size=k)
            v[name] = [[int(i), z.tolist()] for i, z in zip(y, x, strict=True)]
        rows.append(v)
    return rows


def revised(**fields):
    return p.Rule.parse(p.START | fields)


def path():
    return [revised(rank="888h", install="1", restore="2"),
            revised(rank="389d 22fb", install="0", restore="0"),
            None,
            revised(rank="-9c 100gg", update="100e", install="10m 50g"),
            revised(rank="1e", probe="100t 40u")]


class RankTests(unittest.TestCase):
    def test_maximum(self):
        poly = p.Polynomial.parse("rank", " ".join("999"+w for w in "a b c d e f g h i j k l aa bb cc dd".split()))
        x = np.zeros((1, 12, 12), dtype=np.int64)
        x[:, 11] = d.SCALE
        self.assertEqual(d.ranking(poly, x).tolist()[0], list(range(2, 13))+[1])
        self.assertEqual(poly.score(dict.fromkeys(p.FEATURE, d.SCALE), d.SCALE),
                         16*999*d.SCALE*d.SCALE)

    def test_known_solution_and_means(self):
        self.assertEqual(d.solve([[3, 2], [2, 2]], [1, 2]), [-1, 2])
        rows = questions(10, 4)
        a = d.Reference(rows)
        b = d.Reference(deepcopy(rows))
        self.assertEqual(a.export(), b.export())
        self.assertEqual(set(a.export()), set(d.FIXED))
        for r in a.fixed:
            self.assertEqual(a.prior(r), p.scaled(int(d.Endpoint(rows).values(r).sum()), 4*12*p.DEN))
        self.assertEqual(len(set(d.fixed_order("evaluate", 0))), 6)

    def test_reference_with_interaction(self):
        x, y = d.split(questions(122, 4), "held")
        poly = p.Polynomial.parse("rank", "109a 8g 119gi -90dj 17kk")
        ranks = d.ranking(poly, x).tolist()
        for j, rows in enumerate(x.tolist()):
            for q, row in enumerate(rows):
                raw = [109*v[0]*10**6 + 8*v[6]*10**6 + 119*v[6]*v[8] -
                       90*v[3]*v[9] + 17*v[10]**2 for v in row]
                expected = sorted(range(12), key=raw.__getitem__, reverse=True)
                self.assertEqual([expected.index(i)+1 for i in range(12)], ranks[j][q])
        with self.assertRaises(ValueError):
            y[0, 0] = 2


class WalkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref = d.Reference(questions(123, 3))
        cls.rows = questions(97, 4)
        cls.bank = d.Support(cls.rows)

    def run_one(self, mode=walk.Condition(), common=False, journal=0, offers=None, bank=None, current=None):
        return walk.simulate(self.ref, bank or self.bank, "evaluate", journal,
                             offers or path(), mode, common, current)

    def test_support_sealed(self):
        old = self.run_one()
        changed = deepcopy(self.rows)
        for row in changed:
            del row["held"]
        self.assertEqual(old, self.run_one(bank=d.Support(changed)))
        for row in changed:
            for v in row["delay"]:
                v[0] = (v[0]+1) % 12
        first = self.run_one(bank=d.Support(changed))[0]
        self.assertEqual(old[0].step[:9], first.step[:9])
        self.assertNotEqual(old[0].step[9:12], first.step[9:12])

    def test_only_five_queries(self):
        for common in (True, False):
            for width in (12, 7):
                bank = d.Support(questions(99, 3, width))
                trail = []
                def now(j, q):
                    trail.append(("audit", j, q))
                    return bank._answer[j, q]
                def later(j, t):
                    trail.append(("delay", j, t))
                    return bank._delay[j, t-1]
                bank.immediate = now
                bank.response = later
                steps = self.run_one(walk.Condition(delayed="shift"), common, bank=bank)
                self.assertEqual(len({e.step.question for e in steps}), 5)
                self.assertEqual(trail, [z for k, e in enumerate(steps, 1)
                                        for z in (("audit", 0, e.step.question), ("delay", 1, k))])

    def test_exogenous_choices(self):
        for journal in range(4):
            family = self.run_one(common=True, journal=journal)
            order = d.fixed_order("evaluate", journal)
            for i, e in enumerate(family):
                self.assertEqual(e.step.methods(), (order[i], order[i+1], -1 if i == 0 else order[i-1]))
            for k in range(6):
                other = self.run_one(walk.Condition(gate="keep"), True, journal=journal, current=k)
                self.assertEqual([r.step.methods() for r in family], [r.step.methods() for r in other])
                self.assertEqual([r.step.action for r in other], [0]*5)

    def test_eligibility(self):
        t = self.run_one(walk.Condition(gate="accept"))
        self.assertEqual([v.step.choice() for v in t], [1, 2, 2, 4, 5])
        self.assertEqual(t[2].step.install, -1)
        self.assertEqual(t[2].step.restore, 1)
        self.assertEqual(t[2].step.before1, 0)
        self.assertEqual(t[2].step.delayed1, 0)
        same = self.run_one(walk.Condition(gate="accept"), offers=[p.INITIAL, None])
        self.assertTrue(all(v.step.install == -1 and v.step.action == 0 for v in same))

    def test_order_and_ablation(self):
        a = self.run_one(walk.Condition(query="first", delayed="empty"))
        self.assertEqual([s.step.question for s in a], list(range(5)))
        self.assertTrue(all(s.step[-2:] == (0, 0) for s in a))
        b = self.run_one(walk.Condition(gate="no_return"))
        self.assertTrue(all(s.step.action != 2 for s in b))

    def test_repeated_full_control(self):
        for opt in (walk.Condition(), walk.Condition(delayed="empty"), walk.Condition(delayed="shift")):
            a = self.run_one(opt)
            b = self.run_one(opt, offers=path()[:3])
            self.assertEqual(a[:3], b)
            changed = deepcopy(self.rows)
            for slot in set(range(12)) - {e.step.question for e in a}:
                item = changed[0]["audit"][slot]
                item[0] = (item[0]+1) % 12
            self.assertEqual(a, self.run_one(opt, bank=d.Support(changed)))


if __name__ == "__main__":
    unittest.main()
