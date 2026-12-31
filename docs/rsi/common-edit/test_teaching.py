"""Tests of early controls and case selection on artificial integer features only."""
from random import Random
import unittest

import casebooks as c
import teaching as t
from teaching import p


def lesson(seed=701):
    rng = Random(seed)

    def generate():
        rows = [[rng.randrange(1001) for _ in p.FEATURE] for _ in range(80)]
        marks = [int(v[0] + v[8] + rng.randrange(1000) > 1900) for v in rows]
        return t.lists.Marked.load(rows, marks)

    return {key: tuple((i // 2, t.Example(generate(), generate())) for i in range(n)) for key, n in t.TRAIN.items()}


def artificial():
    return [dict(block=b, arm=a, offers=[None, p.INITIAL.export(), None,
                                         dict(p.START, select=str(b + 1) + "r"), None])
            for b in c.BLOCKS for a in c.OLD]


def point(pair, turn=1, option=1, chosen=0, gain=0, regret=0):
    view = dict.fromkeys(p.CREDIT, 0)
    view.update(r=(option - 1) * 1000, w=int(chosen == option) * 1000, y=gain)
    return c.Comparison(pair, turn, option, chosen, 0, tuple(view.values()), regret)


class Controls(unittest.TestCase):
    def test_scaled(self):
        def fit(w, degree=False):
            n = 90 if degree else 12
            return t.lists.Ridge(degree, (351, *w, *(0,) * (n - len(w))))
        self.assertIsNone(t.compact(fit([0])))
        # Round ties to the nearest even integer. An intercept cannot influence the order.
        self.assertEqual(t.compact(fit([-6, 1, 3, 5])).encode(), "-999a 166b 500c 832d")
        model = t.compact(fit([3] * 90, True))
        self.assertEqual({k for w, k in model.terms}, set(p.FEATURE) | {"aa", "ab", "ac", "ad"})
        self.assertEqual(t.compact(fit([10**17, -2])).encode(), "999a")

    def test_schedules(self):
        self.assertEqual(len(set(t.ORDERS)), 12)
        ranks = [p.Polynomial.parse("rank", "1" + x) for x in p.FEATURE[:5]]
        programs = t.common(ranks)
        for n in range(12):
            before = t.offers(programs, n)
            self.assertEqual(before[0], p.INITIAL)
            self.assertEqual(set(before[1:]), set(programs))
            self.assertEqual(t.offers(programs, n, (None, p.INITIAL)),
                             (before[0], before[1], None, before[3], p.INITIAL, before[5]))
        for bad in (-1, True, 12):
            with self.assertRaises(ValueError):
                t.offers(programs, bad)

    def test_no_holdouts(self):
        groups = [[key, i, False] for key, n in t.TRAIN.items() for i in range(n)] + [["title", 818, False]]
        x = {str(k): dict(support=[[0] * 12] * 80, target=[[1] * 12] * 80) for k in range(63)}
        y = {k: dict(support=[1] * 80, target=[0] * 80) for k in x}
        self.assertEqual(len(t.lessons(groups, x, y)["first"]), 24)
        with self.assertRaises(ValueError):
            t.lessons(groups, x, {**y, "63": y["0"]})
        with self.assertRaises(ValueError):
            t.lessons(groups, {**x, "0": {}}, y)

    def test_full_training(self):
        material = lesson()
        result, controls, menu = t.baseline(material)
        self.assertEqual(result["failures"], [])
        self.assertEqual(len(result["differences"]), 10)
        self.assertNotEqual(controls[0], controls[1])
        docs = t.fit_articles(material["fit"])
        scores = t.Scores(docs, material["first"])
        books, summary = c.first_wave(menu, scores)
        self.assertEqual(len(summary["fingerprints"]), 12)
        self.assertEqual(len(scores.table), 6)
        self.assertTrue(all(len(book) >= 120 for book in books))
        chosen, report = c.compare(books, c.selectors(artificial()))
        self.assertFalse(report["passed"])
        self.assertEqual(report["unmet"], ["weak_displaced5", "weak_withheld5"])
        for j in range(12):
            self.assertEqual(chosen[j]["initial"], chosen[j]["shared"])
        later = t.Scores(docs, material["second"])
        subset, _ = c.pool(later, t.offers(menu, 7, (None,)), p.INITIAL)
        self.assertFalse(any(r.turn == 2 and r.option == 1 for r in subset))
        self.assertEqual(len(later.table), 5)


class History(unittest.TestCase):
    def test_not_available(self):
        cases = artificial()
        rules = c.selectors(cases)
        self.assertEqual(rules[8]["paired5"].encode(), "9r")
        self.assertEqual(rules[8]["paired3"], p.INITIAL.select)
        self.assertEqual(rules[8]["shared"], p.INITIAL.select)
        self.assertIsNone(rules[0]["regret"])
        cases[1]["offers"][0] = p.INITIAL.export()
        with self.assertRaises(ValueError):
            c.selectors(cases)

    def test_counts(self):
        self.assertEqual(c.counts(2, (2, 3, 1)), (True, False, False, True, False, False, True))
        self.assertEqual(c.counts(0, (2, None, 4)), (False, False, True, False, True, False, False))
        self.assertEqual(c.counts(1, (2, 1, 1)), (False, True, False, True, False, True, False))
        rows = [dict.fromkeys(c.FIELDS, {1, 2}) for _ in range(12)]
        groups = [(n // 2, 0) for n in range(24)]
        result, failures = c.counts_by_group(rows, groups)
        self.assertEqual(result["missed"], [2, 2])
        self.assertEqual(failures, list(c.FIELDS))
        rows[-1] = dict.fromkeys(c.FIELDS, set(range(6)))
        self.assertEqual(c.counts_by_group(rows, groups)[1], [])

    def test_order(self):
        book = tuple(point(i, gain=i, regret=10 - i) for i in range(10))
        plus, minus = [p.Polynomial.parse("select", k) for k in ("1y", "-1y")]
        self.assertEqual(c.select(book, None), book[:6])
        self.assertEqual(c.select(book, plus), book[4:])
        self.assertEqual(c.select(book, minus), book[:6])
        extra = point(2, 2, 2, 1, 100, 10)
        self.assertEqual(c.select((*book, extra), plus), (extra, *book[5:]))
        self.assertEqual(c.select((*book, point(2, 2, 1, 0, 2)), minus), book[:6])
        with self.assertRaises(ValueError):
            c.select(book[:5], None)
        with self.assertRaises(ValueError):
            c.select((*book, book[0]), plus)

    def test_numerical_multisets(self):
        first = tuple(point(i) for i in range(6))
        second = tuple(point(i + 1) for i in range(6))
        changed = (*second[:4], point(6, gain=-10), point(7, gain=-10))
        self.assertEqual(c.difference(first, second), 0)
        self.assertEqual(c.difference(first, changed[::-1]), 2)
        rows = [dict.fromkeys(c.ARMS, first) for _ in range(12)]
        for j in range(6):
            rows[j]["paired5"] = changed
        self.assertEqual(c.separation(rows)[1], ["weak_recent"])
        for j in range(6, 9):
            rows[j]["paired5"] = changed
        self.assertEqual(c.separation(rows)[1], [])


if __name__ == "__main__":
    unittest.main()
