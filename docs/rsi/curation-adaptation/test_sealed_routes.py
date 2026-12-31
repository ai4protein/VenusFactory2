"""Synthetic agreement across fixed restarts, coupled and evolving review."""
from dataclasses import replace
import json
import unittest

import sealed_routes as r
from paired_comparisons import TESTS, examine
from test_writing_schedule import data, wide
from shortlists import Ridge

p = r.p


def random_trial():
    fit, parts = data()
    example = parts[0][0]
    weights = (Ridge(False, (0, 2) + (0,) * 11), Ridge(True, (1, -3) + (0,) * 89))
    rules = [p.Rule.parse(dict(p.START, rank="1" + letter, install=f"{2 * i - 7} 1g 1x",
                               restore=f"{2 * i - 9} 2f 1m", probe=f"{2 * i - 11} 2t 2v 1w"))
             for i, letter in enumerate("acdefghijkl")]
    menu = r.Block(((p.INITIAL, wide(), *rules[:4]),
                    (p.INITIAL, wide(), *rules[4:8]),
                    (p.INITIAL, wide(), *rules[8:], None)))
    return r.Session(fit, weights), example, menu


class Sealing(unittest.TestCase):
    def test_scope(self):
        session, pair, block = random_trial()
        with self.assertRaises(ValueError):
            session.evaluate(block, pair.support, pair.target)
        with self.assertRaises(ValueError):
            session.evaluate(block, pair.support.document, pair.target.document)
        with self.assertRaises(ValueError):
            r.Block((block.menus[0], block.menus[1][:-1], block.menus[2]))
        with self.assertRaises(ValueError):
            r.Block((block.menus[0], (p.INITIAL, None, None, None, None, None), block.menus[2]))

    def test_all_routes(self):
        session, pair, block = random_trial()
        full = session.evaluate(block, pair.support, pair.target.document)
        trace = full.archive()
        self.assertEqual(len(trace["choices"]), 3 * (9 + 3 * 3 * 6))
        self.assertEqual(len(trace["bounds"]), len(TESTS))
        self.assertNotIn("document", json.dumps(trace))
        self.assertEqual(trace, session.evaluate(block, pair.support, pair.target.document).archive())
        for arm in range(3):
            self.assertEqual(len(trace["observations"][arm]["reviews"]), 4)
            self.assertEqual(len(trace["observations"][arm]["native"]), 5)
            for mode in ("probe", "fixed", "masked"):
                for g in range(6):
                    for donor in range(3):
                        override = block.effective(donor, g)
                        test = full.run(arm, mode, override)
                        fresh = r.Episode(block.menus[arm], full.episodes[arm].sheets)
                        expected = fresh.run(mode, override, details=True)[1]
                        self.assertEqual(test, expected)
        self.assertEqual(full.paths["F", 2, 5, 0], full.paths["F", 2, 4, 0])
        self.assertEqual(block.effective(2, 5), block.effective(2, 4))
        self.assertTrue(all(x[0] == x[1] for x in full.paths["coupled", 1]))
        self.assertTrue(all(x[0] != 2 for x in full.paths["no_rank_return", 1]))
        self.assertTrue(all(x[1] != 2 for x in full.paths["no_review_return", 1]))

    def test_separation(self):
        session, pair, block = random_trial()
        left = session.evaluate(block, pair.support, pair.target.document)
        right = session.evaluate(block, pair.support, pair.support.document)
        self.assertEqual(left.paths, right.paths)
        self.assertEqual(left.archive()["observations"], right.archive()["observations"])
        self.assertNotEqual(left.options, right.options)
        zeroes = replace(pair.support, mask=0)
        rerun = session.evaluate(block, zeroes, pair.target.document)
        self.assertEqual(left.options, rerun.options)
        self.assertNotEqual(left.archive()["observations"], rerun.archive()["observations"])
        values, _ = examine(left.book, pair.target.mask)
        contrary, _ = examine(left.book, ((1 << 80) - 1) ^ pair.target.mask)
        self.assertEqual(values, tuple(-v for v in contrary))

    def test_no_offers(self):
        session, pair, _ = random_trial()
        empty = r.Block(((p.INITIAL,) + (None,) * 5,) * 3)
        full = session.evaluate(empty, pair.support, pair.target.document)
        self.assertTrue(all(all(s == (0, 0, 0, 0) for s in z) for z in full.paths.values()))
        for test, bound in zip(TESTS, full.limits, strict=True):
            if test.name not in ("N_vs_linear", "N_vs_quadratic"):
                self.assertEqual(bound, 0)
        self.assertTrue(all(t[2:] == (0, 0, 0, 0) for t in empty.repetitions()))

    def test_repeated(self):
        session, pair, _ = random_trial()
        test = r.Block(((p.INITIAL,) * 6,) * 3)
        self.assertTrue(all(t[2:] == (1, 1, 1, 1) for t in test.repetitions()))
        full = session.evaluate(test, pair.support, pair.target.document)
        self.assertTrue(all(len(set(v)) == 1 for v in full.book.values()))
        self.assertTrue(all(z[0] == 1 and z[1] == 0 for z in full.paths["latest", 1]))
