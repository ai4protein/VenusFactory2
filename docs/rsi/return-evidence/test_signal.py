"""Exercises use small simulated menus and a complete synthetic writer block."""
from collections import Counter, defaultdict
from copy import deepcopy
from itertools import product
import unittest

import joint_signal as audit
import read_signal as reader
from test_assessment_inputs import actors, dummy

Decision = audit.quality.Decision


class Grades(unittest.TestCase):
    def test_single(self):
        self.assertEqual(audit.intersect(Decision(0, (0, None, None)), Decision(0, (1, None, None))),
                         ("only", 0, 0, 1))

    def test_ties(self):
        votes = (Decision(1, (1, 1, 1)), Decision(1, (1, 1, 0)), Decision(1, (0, 2, 1)))
        self.assertEqual([audit.intersect(d, Decision(1, (1, 0, 3))) for d in votes],
                         [("flat", 0, 3, 0), ("joint", 2, 3, 0), ("strict", 3, 3, 0)])

    def test_every_small_menu(self):
        for optional in ((), (1,), (2,), (1, 2)):
            slots = [0, *optional]
            def unpack(a):
                return tuple(a[slots.index(i)] if i in slots else None for i in range(3))
            forms = [unpack(x) for x in product(range(3), repeat=len(slots))]
            for a, b, pick in product(forms, forms, slots):
                row = dict.fromkeys(reader.COLUMNS, 0)
                audit.update(row, Decision(pick, a), Decision(pick, b), verify=True)
                reader.check_one(row)
                self.assertEqual(reader.grade(row, "flag"), int(a[pick] < max(a[i] for i in slots)))

    def test_unaligned(self):
        a = Decision(0, (1, 2, None))
        for b in (Decision(0, (0, None, 1)), Decision(1, (2, 1, None))):
            with self.assertRaises(ValueError):
                audit.intersect(a, b)
        with self.assertRaises(ValueError):
            audit.intersect(Decision(0, (3, 1, None)), a)


class Reading(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Same simulated choices, two different targets per panel. Keep one of each pair.
        evals = audit.source.trial.Replays(*actors())
        inputs, labels = dummy(2)
        example = evals.run(*inputs[783])
        masks = [labels[783], labels[784], 0, (1 << 80) - 1]
        matches = {783 + i: n for i, n in enumerate(masks)}
        labels = [(reader.PANELS[i // 2], 10 + i, i % 2 == 0) for i in range(4)]
        stream = ((i, example) for i in matches)
        cls.rows = audit.summarize([None] * 783 + labels, matches, stream, True)
        cls.roles = {name: dict(pairs=2, retained=1) for name in reader.PANELS}
        cls.scores = {}
        for j, name in enumerate(reader.PANELS):
            counts = {arm: defaultdict(Counter) for arm in reader.ARMS}
            for flag in masks[j * 2:j * 2 + 2]:
                for record in example:
                    for arm, modes in audit.quality.score(record, flag)["errors"].items():
                        for metric, values in modes.items():
                            counts[arm][metric].update(values)
            cls.scores[name] = dict(errors=counts)

    def test_both_margins(self):
        rebuilt = reader.parse(audit.encode(self.rows))
        self.assertEqual(rebuilt, self.rows)
        reader.check_table(rebuilt, self.roles, self.scores)
        for arm in reader.ARMS:
            counts = reader.aggregate(rebuilt, ("title", "all", arm, "active"))
            self.assertEqual(counts["target_loss"], 0)

    def test_bad_margins(self):
        for field in ("target_loss", "n", "delayed_optimal", "max_loss", "disjoint"):
            changed = deepcopy(self.rows)
            changed["keyword", "no_shared_author", "initial", "J1", 1][field] += 1
            with self.assertRaises(ValueError):
                reader.check_table(changed, self.roles, self.scores)
        changed = deepcopy(self.scores)
        changed["title"]["errors"]["initial"]["target_Z1"]["turns"] += 1
        with self.assertRaises(ValueError):
            reader.check_table(self.rows, self.roles, changed)

    def test_wrong_row_order(self):
        head, a, b, rest = audit.encode(self.rows).split(b"\n", 3)
        for raw in (b"\n".join((head, b, a, rest)), b"\n".join((head, b, rest))):
            with self.assertRaises(ValueError):
                reader.parse(raw)


if __name__ == "__main__":
    unittest.main()
