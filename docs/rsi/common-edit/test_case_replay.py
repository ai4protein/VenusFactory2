"""Independent checks of the complete training procedure, including absent submissions."""
import unittest

import casebooks
import teaching
from test_teaching import lesson, artificial
import read_controls
import read_casebooks as second


def extract(data):
    x, y, g = {}, {}, []
    for name in ("fit", "first", "second"):
        for group, pair in data[name]:
            k = str(len(g))
            g.append([name, group, False])
            x[k], y[k] = {}, {}
            for side in ("support", "target"):
                doc = getattr(pair, side)
                x[k][side] = list(map(list, doc.document.vectors))
                y[k][side] = [(doc.mask >> r) & 1 for r in range(80)]
    return x, y, g


class Comparisons(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = lesson(1572)
        cls.vectors, cls.marks, cls.groups = extract(cls.data)
        cls.training, _, cls.programs = teaching.baseline(cls.data)
        cls.fit = teaching.fit_articles(cls.data["fit"])
        cls.history = second.History(cls.vectors, cls.marks)

    def test_readback(self):
        self.assertEqual(teaching.lessons(self.groups, self.vectors, self.marks), self.data)
        actual = read_controls.audit(self.vectors, self.marks, self.training)
        self.assertEqual([m.mask for m in self.fit], [n for _, n in actual])
        scores = teaching.Scores(self.fit, self.data["first"])
        books, summary = casebooks.first_wave(self.programs, scores)
        alt = second.verify_first(self.history, self.training, self.groups, summary)
        for index, rules in enumerate(casebooks.selectors(artificial())):
            for poly in rules.values():
                r, items = second.highest(alt[index], None if poly is None else poly.encode())
                chosen = casebooks.select(books[index], poly)
                self.assertEqual(r, casebooks.receipt(chosen))
                self.assertEqual(items, casebooks.message(chosen))
        with self.assertRaises(ValueError):
            second.verify_first(self.history, self.training, self.groups, dict(summary, fingerprints=[]))

    def test_next(self):
        scores = teaching.Scores(self.fit, self.data["second"])
        primary = teaching.p
        rule = primary.Rule.parse(dict(primary.START, rank="100i -99k -4g", update="81j 2m -3ee",
                                      install="1q -2g 3", restore="2x 1"))
        for first in [None, primary.INITIAL, rule]:
            for b in (0, 8):
                menu = teaching.offers(self.programs, b, (first,))
                bank, _ = casebooks.pool(scores, menu, first or primary.INITIAL)
                restored, _ = self.history.read(self.training, b, (None if first is None else first.export(),))
                self.assertEqual(restored, [(z.location(), z.message(), z.regret) for z in bank])

    def test_degenerate(self):
        doc = teaching.lists.Marked.load([[0] * 12] * 80, [0] * 80)
        data = {"fit": tuple((0, teaching.Example(doc, doc)) for _ in range(15)), "first": (), "second": ()}
        expected, _, menus = teaching.baseline(data)
        self.assertIsNone(menus)
        self.assertIn("zero_fit", expected["failures"])
        x, y, _ = extract(data)
        read_controls.audit(x, y, expected)

    def test_change(self):
        term = [999, 50, 11, -9] + [0] * 9
        self.assertEqual(read_controls.reduced(term), teaching.compact(teaching.lists.Ridge(False, tuple(term))).encode())
        self.assertEqual(second.alt.scale(1, 16), 63)
        self.assertEqual(second.alt.scale(-1, 16), -63)


if __name__ == "__main__":
    unittest.main()
