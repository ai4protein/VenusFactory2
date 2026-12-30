"""Adversarial tests of common opportunities, eligibility and gate transfer."""

from unittest import TestCase

from controls import REFERENCE, estimates, select, solve
from succession import GOVERNORS, apply_gate, common, drafts, govern
from test_trial import invented
from trial import INITIAL, Program, UNSEEN, observe, prepare, trials


def new(g, approve="d"):
    return Program(dict(INITIAL.export(), choose=["sub", "d", g], approve=approve))


def table(*levels):
    return tuple((x,) * 4 for x in levels)


class Management(TestCase):
    def setUp(self):
        self.cards = (
            table(100, 700, 300, 700),
            table(500, 300, 300, 700),
            table(400, 200, 900, 900),
            table(700, 900, 500, 500),
            table(300, 300, 100, 100),
        )

    def test_returns(self):
        attempts = tuple(new(i) for i in range(1, 5))
        acts = {
            s: govern(1, attempts, self.cards, s, self.cards if s == "other" else None)
            for s in GOVERNORS
        }
        self.assertEqual(acts["active"], acts["audit"])
        self.assertEqual(acts["active"], acts["other"])
        self.assertEqual(
            [x.action for x in acts["active"]], ["install", "restore", "install", "restore"]
        )
        self.assertEqual([x.actor for x in acts["active"]], [0, 1, 0, 3])
        self.assertEqual([x.after for x in acts["active"]], [1, 0, 3, 0])
        self.assertEqual(acts["stale"][1].action, "keep")
        self.assertEqual(acts["active"][1].previous, 0)
        self.assertIsNone(acts["active"][2].previous)
        self.assertEqual(acts["active"][1].scores, (0, -100, 400))
        self.assertTrue(all(x.after == 0 for x in acts["fixed"]))
        self.assertTrue(all(x.action == "install" for x in acts["always"]))
        self.assertFalse(any(x.action == "restore" for x in acts["no_return"]))
        self.assertEqual(acts["no_return"][1].action, "keep")
        altered = (
            self.cards[0],
            self.cards[1],
            table(400, 200, 900, 900),
            table(700, 1, 900, 0),
            self.cards[4],
        )
        self.assertEqual(govern(1, attempts, altered)[:2], acts["active"][:2])

    def test_authority(self):
        for approve, action in [(0, "keep"), (["sub", 0, "d"], "install"), ("d", "restore")]:
            p = new(1, approve)
            proposals = (p, new(2))
            path = govern(42, proposals, self.cards[:3])
            self.assertEqual(path[1].action, action)
            self.assertEqual(path[1].actor, 1)
            self.assertEqual(govern(42, proposals, self.cards[:3], "audit")[1].action, "restore")

    def test_repeat_and_missing(self):
        p = new(1)
        seq = (None, INITIAL, p, p)
        self.assertEqual(drafts(seq), (INITIAL, INITIAL, INITIAL, p, p))
        path = govern(3, seq, (self.cards[0],) * 3 + (self.cards[3],) * 2)
        self.assertEqual([d.action for d in path], ["failed", "repeat", "install", "repeat"])
        self.assertEqual([len(d.available) for d in path], [0, 0, 2, 0])
        for mode in GOVERNORS:
            data = (self.cards[0], self.cards[1], self.cards[0])
            path = govern(7, (p, INITIAL), data, mode, data if mode == "other" else None)
            if path[0].action == "install":
                self.assertEqual(path[1].available, (0, 2))
        with self.assertRaises(ValueError):
            govern(9, (p, INITIAL), self.cards[:3])
        with self.assertRaises(ValueError):
            govern(9, (p,), self.cards[:2], "other")


class Comparators(TestCase):
    def test_ridge(self):
        self.assertAlmostEqual(solve([[1.0], [1.0]], [1.0, 2.0], [1.0, 3.0])[0], 1.75 / 1.02)
        for b in solve([[1.0, 1.0], [1.0, 1.0]], [1.0, 1.0], [1.0, 1.0]):
            self.assertAlmostEqual(b, 1 / 2.02)

    def test_balance(self):
        data = invented()
        training = prepare(data, [[0, 1], [2, 3], [4, 5], [6, 7]])
        equal, p1, b1 = estimates(training, "aligned")
        moved, p2, b2 = estimates(training, "rotated")
        self.assertEqual(equal, moved)
        self.assertNotEqual(p1, p2)
        self.assertNotEqual(b1, b2)
        seen = observe(data, [8, 9, 10])
        issues = trials(seen)
        bank = select(training, issues)
        self.assertTrue(set(REFERENCE) <= set(bank))
        audit = common(issues, bank, seen, UNSEEN)
        reused = common(issues, bank, seen, UNSEEN, "stale")
        check = apply_gate(INITIAL, reused)
        for j in issues:
            self.assertEqual(len(audit[j]), 24)
            self.assertEqual(bank["keep"][j], (0,) * 24)
            self.assertEqual(bank["install"][j], (1,) * 24)
            self.assertNotIn(2, check[j])
            for i, q in enumerate(issues[j]):
                self.assertEqual(
                    bank["audit"][j][i], tuple(map(sum, q.audit)).index(max(map(sum, q.audit)))
                )
                self.assertEqual(audit[j][i].origin, reused[j][i].origin)
                self.assertEqual(audit[j][i].methods, reused[j][i].methods)
