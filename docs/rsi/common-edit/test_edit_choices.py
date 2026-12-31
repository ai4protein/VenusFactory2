"""Compare each decision, observed history, offer and subset before target scoring."""
from dataclasses import replace
from random import Random
import unittest

from literature_http import pack
import edit_choices as main
import read_choices as second
from test_teaching import lesson
from test_edit_schedule import longest


def make(seed=857):
    rng = Random(seed)
    p = main.t.p
    data = lesson(seed)
    base, fits, common = main.t.baseline(data)
    choices = [None, None, longest(), p.INITIAL, *common]
    choices.extend(p.Rule.parse(dict(p.START, rank="8g -16k", install=x, restore=y, probe=z, update=w))
                   for x, y, z, w in (("3", "-2", "4", "0"), ("-2", "3", "-7", "600j -1l"),
                                      ("-1g 1x", "2o -4h", "1t -4c", "60j -2a 5le")))
    rows = []
    for b in range(12):
        for j, a in enumerate(second.NAMES):
            edits = ([None, None] if (j + b) % 13 == 0 else
                     [None, p.INITIAL] if (j + b) % 13 == 3 else rng.choices(choices, k=2))
            rows.append(dict(block=b, arm=a, edits=[v.export() if v else None for v in edits]))
    fitting = main.t.fit_articles(data["fit"])
    return data, main.blocks(common, rows), main.Evaluation(fitting, fits), second.Checker(
        base, rows, [(u.document.vectors, u.mask) for u in fitting])


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.material, cls.blocks, cls.main, cls.reader = make()
        cls.demo = cls.material["first"][5][1]

    def test_equivalent(self):
        for b, block in enumerate(self.blocks):
            sample = self.material["first"][b][1]
            first, target = sample.support, sample.target.document
            recap = self.reader.read(b, first.document.vectors, first.mask, target.vectors)
            trace = self.main.evaluate(block, first, target)
            self.assertEqual(pack(trace), pack(recap))
            self.assertEqual(pack(main.paths(trace)), pack(second.extract(recap)))
            for tag in second.NAMES:
                paths = trace["edits"][tag]
                self.assertEqual(len(paths["next_choice"]), 4)
                self.assertEqual(len(paths["routes"]), 10)
                self.assertEqual(len(paths["trace"]), 5)
                for j, offer in enumerate(paths["offers"]):
                    if offer is None:
                        self.assertTrue(all(v[2 * j + 1][0] != 1 for v in paths["routes"].values()))

    def test_marked_second_refused(self):
        with self.assertRaises(ValueError):
            self.main.evaluate(self.blocks[0], self.demo.support, self.demo.target)
        with self.assertRaises(ValueError):
            self.main.evaluate(self.blocks[0], self.demo.support.document, self.demo.target.document)
        with self.assertRaises(ValueError):
            replace(self.blocks[0], paired=self.blocks[0].paired[:-1])
        with self.assertRaises(ValueError):
            replace(self.blocks[0], common=self.blocks[0].common[:-1])

    def test_missing(self):
        block = self.blocks[0]
        self.assertEqual(block.paired[0], (None, None))
        result = self.main.evaluate(block, self.demo.support, self.demo.target.document)
        paths = main.paths(result)["initial"]
        self.assertEqual(paths["D1"], paths["D2"])
        self.assertEqual(paths["D1"], paths["static"])
        self.assertEqual(paths["J1"], paths["J2"])
        self.assertEqual(paths["N"], paths["frozen"])
        for name in ("initial", "shared", "regret"):
            self.assertEqual(paths["latest"], main.paths(result)[name]["latest"])

    def test_label_independence(self):
        demo = self.demo
        other = replace(demo, target=replace(demo.target, mask=demo.target.mask ^ ((1 << 80) - 1)))
        def run(example):
            return pack(self.main.evaluate(self.blocks[11], example.support, example.target.document))
        self.assertEqual(run(demo), run(other))


if __name__ == "__main__":
    unittest.main()
