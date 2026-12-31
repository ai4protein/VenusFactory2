"""Use synthetic labels only to exercise independent releases and role boundaries."""
from copy import deepcopy
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

import assessment_inputs as reader
from exercise_edits import example


def studies():
    result, first = [], 0
    for role, count in (*reader.TRAIN.items(), ("keyword", 48), ("title", 48)):
        for idx in range(count):
            result.append([role, first + idx // 2, role in reader.HOLD and idx % 4 == 1])
        first += (count + 1) // 2
    return result


def actors(seed=271201):
    t = reader.stage.teaching
    rng = Random(seed)
    def obs():
        return t.lists.Marked.load(*example(rng))
    fit = tuple((j // 2, t.Example(obs(), obs())) for j in range(15))
    base, controls, offers = t.baseline({"fit": fit})
    rules = [None, *offers, t.p.INITIAL]
    rules.extend(t.p.Rule.parse(dict(t.p.START, rank="4f 3i", install=a, restore=b, update=c, probe=d))
                 for a, b, c, d in (("3", "-2", "0", "4"), ("-2", "3", "600j -1l", "-7"),
                                    ("-1g 1x", "2o -4h", "60j -2a 5le", "1t -4c")))
    submissions = []
    for writer in range(12):
        for arm in reader.DESIGN.ARMS:
            values = rng.choices(rules, k=2)
            if writer == 0 and arm in ("initial", "shared"):
                values = [None, None]
            submissions.append(dict(block=writer, arm=arm, edits=[x.export() if x else None for x in values]))
    return t.fit_articles(fit), controls, base, offers, submissions


def dummy(n=96, seed=1543):
    t = reader.stage.teaching
    rng = Random(seed)
    cases, targets = {}, {}
    for i in range(783, 783 + n):
        observed = t.lists.Marked.load(*example(rng))
        x, y = example(rng)
        cases[i] = observed, t.lists.Document.load(x)
        targets[i] = (0 if i % 48 == 15 else (2**80 - 1) if i % 48 == 16 else t.lists.flags(y))
    return cases, targets


class Allocation(unittest.TestCase):
    def test_manipulated_cluster(self):
        rows = studies()
        table = reader.frames(rows)
        self.assertEqual([len(g[1].parts()) for g in table.values()], [24, 24])
        for idx, target, value in ((829, 1, 0), (879-1, 0, "keyword"), (11, 2, True),
                                   (801, 0, "other"), (0, 1, 30), (0, 1, False), (825, 2, 0)):
            altered = deepcopy(rows)
            altered[idx][target] = value
            with self.assertRaises(ValueError):
                reader.frames(altered)

    def test_positions(self):
        data = {"783": {"support": [0] * 79 + [1]}}
        self.assertEqual(reader.marked(data, 1, "support"), {783: 2**79})
        with self.assertRaises(ValueError):
            reader.marked(data, 1, "target")
        with self.assertRaises(ValueError):
            reader.marked(data, 2, "support")
        data["783"]["support"][2] = True
        with self.assertRaises(ValueError):
            reader.marked(data, 1, "support")

    def test_barrier(self):
        with TemporaryDirectory() as name, patch.object(reader, "home", return_value=Path(name).resolve()):
            with (patch.object(reader, "document", side_effect=ValueError),
                  patch.object(reader.VIEW, "build") as project):
                with self.assertRaises(ValueError):
                    reader.project("support", "absent", False)
                with self.assertRaises(ValueError):
                    reader.project("target", "absent", False)
                project.assert_not_called()
            with self.assertRaises(ValueError):
                reader.labels("teaching")
        with self.assertRaises(ValueError):
            reader.run(["--download", "ignored"])


if __name__ == "__main__":
    unittest.main()
