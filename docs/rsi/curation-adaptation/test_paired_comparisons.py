"""Tests compare the 32 contrasts against explicit scalar calculations."""
from collections import Counter
from random import Random
import unittest

import paired_comparisons as c

LO = (1 << 16) - 1
HI = LO << 64


def prepare():
    rng = Random(2048)

    def new():
        return sum(1 << i for i in rng.sample(range(80), 16))

    book = {}
    for code in c.KEYS:
        for g in range(6):
            for arm in range(3):
                if not arm or g >= 2:
                    menus = [[new() for _ in range(5)] for _ in range(3)]
                c.select(code, menus, arm, g, book)
    book["C", 0, 5] = tuple(new() for _ in range(12))
    for label in c.FIXED:
        book[label, 0, 5] = (new(),)
    for kind in ("D", "N"):
        for g in range(6):
            for arm in range(3):
                if not arm or g >= 2:
                    val = (new(),) if g else book["static", 0, 5]
                book[kind, arm, g] = val
    book["latest", 0, 5] = book["D", 0, 5]
    return book


def direct(book, target):
    def metric(k, g=5, a=0):
        if k.startswith("L"):
            return metric("F" + k[1:], g, a) - metric("Z" + k[1:], g, a)
        collection = book[k, a, g]
        return sum(sum(bool((m & target) & (1 << i)) for i in range(80)) for m in collection) * 24 // len(collection)

    def change(k, a=0):
        return metric(k, 5, a) - metric(k, 1, a)

    rows = [change("S"), change("S*"), change("S") - change("S", 1), change("S") - change("S", 2),
            metric("S") - metric("S", 0), metric("S") - metric("C"),
            change("F"), change("L"), change("L*"), metric("L"),
            change("L") - change("L", 1), change("L") - change("L", 2)]
    for g in range(2, 6):
        for item in ("S", "L"):
            rows.append(metric(item, g) - metric(item, g - 1))
    for control in ("static", "latest", "greedy", "frozen", "coupled", "cumulative",
                    "no_review_return", "no_rank_return", "linear", "quadratic"):
        rows.append(metric("N") - metric(control))
    rows.extend(metric("N") - metric("N", 5, arm) for arm in (1, 2))
    return tuple(rows)


class Pairing(unittest.TestCase):
    def test_complete(self):
        self.assertEqual(c.UNITS, 384)
        self.assertEqual(len(c.TESTS), len(set(c.NAMES)))
        self.assertEqual(Counter(t.group for t in c.TESTS),
                         dict(succession=6, history=6, persistence=8, evolving=12))
        self.assertEqual([t.name for t in c.TESTS if t.threshold],
                         ["S_change", "F_change", "L_change", "N_vs_static"])

    def test_order(self):
        book = {}
        c.select("S", [list(range(i * 5, i * 5 + 5)) for i in range(3)], 1, 2, book)
        self.assertEqual(book["S", 1, 2], (1, 2, 3, 4, 6, 7, 8, 9, 11, 12, 13, 14))
        self.assertEqual(book["S*", 1, 2], (1, 2, 3, 4, 11, 12, 13, 14))
        self.assertEqual(book["S+", 1, 2], (6, 7, 8, 9))
        self.assertEqual(book["S.end", 1, 2], (4, 9, 14))
        self.assertEqual(book["S.matched", 1, 2], (1, 2, 3, 4))

    def test_ceiling(self):
        self.assertEqual(c.difference((LO,), (HI,)), c.UNITS)
        self.assertEqual(c.difference((LO,), (LO,)), 0)
        self.assertEqual(c.difference((LO,), (LO << 1,)), 24)
        self.assertEqual(c.difference((LO,) * 12, (LO,) * 11 + (LO << 1,)), 2)
        self.assertEqual(c.difference((LO,) * 8, (LO,) * 7 + (LO << 1,)), 3)
        for n in (1, 3, 4, 8, 12):
            self.assertEqual(c.difference((LO,) * n, (HI,) * n), 384)
        book = prepare()
        highs = c.bounds(book)
        self.assertEqual(len(highs), 32)
        for target in [0, c.GREAT, LO, HI, *(1 << i for i in range(80))]:
            observed, all_measures = c.examine(book, target)
            self.assertEqual(observed, direct(book, target))
            self.assertTrue(all(abs(u) <= h for u, h in zip(observed, highs, strict=True)))
            if target in (0, c.GREAT):
                self.assertEqual(set(observed), {0})
                self.assertEqual(set(all_measures.values()), {384 if target else 0})

    def test_repeated(self):
        book = {k: (LO,) * len(v) for k, v in prepare().items()}
        self.assertEqual(set(c.bounds(book)), {0})
        self.assertEqual(set(c.examine(book, LO)[0]), {0})

    def test_guard(self):
        book = prepare()
        for key in [("S", 1, 1), ("N", 0, 0), ("N", 1, 1), ("D", 2, 1), ("latest", 0, 5),
                    ("F", 2, 0), ("Z", 2, 1)]:
            with self.assertRaises(ValueError):
                c.bounds({**book, key: (HI,) * len(book[key])})
        for bad in (-1, True, 1 << 80, [], None):
            with self.assertRaises(ValueError):
                c.score(book, bad)
        for bad in ((), (0,), (1 << 80,), (True,), (LO, LO)):
            with self.assertRaises(ValueError):
                c.bounds({**book, ("linear", 0, 5): bad})
