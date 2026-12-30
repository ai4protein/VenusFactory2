from dataclasses import FrozenInstanceError
from itertools import product
import unittest

from agent.scientist.evidence_lab import audit_policy as p

A = tuple(range(1, 13))
B = A[::-1]
C = (2, 1, *A[2:])
WIN = p.DEN
HALF = p.DEN // 2


def rule(**edits):
    return p.Rule.parse(p.START | edits)


def trial(orders=(A, B, C), audited=(HALF, WIN, HALF), prior=(900, 910, 870)):
    _, features, rates = p.inspect_pool(p.INITIAL, {2: orders})
    return p.before(3, audited, prior, features, rates)


class RuleLanguage(unittest.TestCase):
    def test_rounding(self):
        for a, b, z in ((1, 2000, 1), (-1, 2000, -1), (1, 3, 333),
                        (2, 3, 667), (0, 2, 0), (-3, 2, -1000)):
            self.assertEqual(p.scaled(a, b), z)
        self.assertEqual([r*i for i, r in enumerate(p.RECIPROCAL)][1:], [27720]*12)

    def test_canonical_and_immutable(self):
        alg = rule(rank="17li -4b 7aa")
        v = alg.export()
        self.assertEqual(v["rank"], "7aa -4b 17il")
        self.assertEqual(p.Rule.parse(v), alg)
        self.assertEqual(rule(rank="17il 7aa -4b"), alg)
        with self.assertRaises(FrozenInstanceError):
            alg.probe = p.INITIAL.rank
        self.assertEqual(alg.rank.score(dict(a=1000, b=200, i=1000, l=400)), 13000000)

    def test_inputs(self):
        for k, value in (("probe", "3y"), ("probe", "1m"), ("install", "2y"),
                         ("restore", "3e"), ("rank", "1z"), ("rank", "0"),
                         ("rank", "1"), ("rank", "9a 1ab 2ba"),
                         ("rank", "0001b"), ("rank", "0l"), ("rank", "1000i"),
                         ("update", ""), ("update", "9ü"), ("select", "_"),
                         ("probe", 1), ("select", "3abc"), ("probe", "1" * 201),
                         ("update", " ".join("1"+s for s in p.CREDIT))):
            with self.subTest(k=k, value=value):
                with self.assertRaises(ValueError):
                    rule(**{k: value})
        with self.assertRaises(ValueError):
            rule(unused="1")
        with self.assertRaises(ValueError):
            p.Polynomial("rank", ((True, "a"),))

    def test_credit_scale(self):
        self.assertEqual(rule(update="100m").credit({"m": 987}), 987)
        self.assertEqual(rule(update="50m 50y").credit({"m": 987, "y": -208}), 390)
        self.assertEqual(rule(update="-999").credit({}), -1000)
        self.assertEqual(rule(update="0").credit({}), 0)


class AuditAllocation(unittest.TestCase):
    def test_blind(self):
        self.assertEqual(p.disagreement(A, A), (0, 0, 0, 0))
        self.assertEqual(p.disagreement(A, B), (1000, 917, 1000, 1000))
        self.assertEqual(p.disagreement(A, C), (1000, 500, 0, 28))
        self.assertEqual(p.disagreement(B, A), p.disagreement(A, B))
        m = {2: (A, C, None), 7: (A, B, None), 1: (A, A, None)}
        i, view, rates = p.inspect_pool(p.INITIAL, m)
        self.assertEqual((i, rates), (7, (667, 0)))
        self.assertEqual(view["i"], 1000)
        self.assertEqual(view["r"], 0)
        self.assertEqual(p.inspect_pool(rule(probe="0"), m)[0], 1)
        self.assertEqual(set(view), set(p.PROBE))
        self.assertTrue(set("sgmyl").isdisjoint(view))

    def test_gates(self):
        z = trial()
        self.assertEqual(set(z[1]), set(p.VIEW)-{"m", "n"})
        self.assertEqual((z[1]["g"], z[1]["f"], z[1]["a"]), (500, 100, 600))
        self.assertEqual((z[2]["k"], z[2]["r"], z[2]["o"]), (100, 1000, 500))
        self.assertEqual(p.choose(rule(), z, (0, 0)), 1)
        self.assertEqual(p.choose(rule(install="0", restore="0"), z, (0, 0)), 0)
        self.assertEqual(p.choose(rule(install="10", restore="10"), z, (0, 0)), 1)
        self.assertEqual(p.choose(rule(install="1", restore="2"), z, (0, 0)), 2)

    def test_holes(self):
        z = trial((A, None, None), (WIN, None, None), (950, None, None))
        self.assertEqual(p.choose(rule(install="100", restore="100"), z, (0, 0)), 0)
        self.assertEqual(p.relearn(rule(), [(z, 0, (WIN, None, None))]), (0, 0))
        z = trial((A, None, B), (HALF, None, WIN), (950, None, 950))
        self.assertEqual(p.choose(rule(), z, (0, 0)), 2)
        self.assertEqual(p.relearn(rule(), [(z, 2, (WIN, None, HALF))]), (0, -200))
        with self.assertRaises(ValueError):
            p.after(z, (0, 0), (WIN, HALF, HALF), 2)

    def test_history_changes_decision(self):
        z = trial()
        learner = rule(install="-1 10m", restore="-1 10m", update="100e")
        self.assertEqual(p.choose(learner, z, (0, 0)), 0)
        history = [(z, 0, (HALF, WIN, HALF))]
        state = p.relearn(learner, history)
        self.assertEqual(state, (1000, 0))
        self.assertEqual(p.choose(learner, z, state), 1)
        history.append((z, 1, (WIN, HALF, WIN)))
        self.assertEqual(p.relearn(learner, history), (-1000, 1000))
        self.assertEqual(p.choose(learner, z, p.relearn(learner, history)), 2)
        history.append((z, 2, (WIN, HALF, HALF)))
        self.assertEqual(p.relearn(learner, history), (0, -1000))
        self.assertEqual(p.relearn(rule(update="100y"), history), (-500, -500))

    def test_direction(self):
        for vals in product((HALF, WIN), repeat=3):
            for chosen in range(3):
                z = p.after(trial(), (0, 0), vals, chosen)
                for i in (1, 2):
                    self.assertEqual(set(z[i]), set(p.CREDIT))
                    if i == chosen:
                        expected = -1000 if vals[i] < vals[0] else 0
                    else:
                        expected = 1000 if vals[i] > vals[chosen] else 0
                    self.assertEqual(z[i]["e"], expected)

    def test_stack(self):
        s = p.transition((0,), 1, 1)
        self.assertEqual(p.transition(s, 2, 0), (0, 1))
        self.assertEqual(p.transition(s, None, 2), (0,))
        self.assertEqual(p.transition(p.transition(s, 3, 1), 4, 2), s)
        for stack, offer, chosen in (((0,), 1, 2), ((0,), None, 1), ((0, 1), 1, 0),
                                     ((0, 0), 2, 1), ((0,), 7, 1), ((0,), 1, True)):
            with self.assertRaises(ValueError):
                p.transition(stack, offer, chosen)


if __name__ == "__main__":
    unittest.main()
