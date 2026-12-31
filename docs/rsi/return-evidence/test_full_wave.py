"""Synthetic waves exercising the full size, rare events, missing drafts and order changes."""
from random import Random
import unittest

from archive_client import pack
import full_wave as wave
import replay_wave as replay
import teach_intake as stage
from full_wave import t, cases


def synthetic(seed=7203):
    rng = Random(seed)
    groups, x, y = [], {}, {}
    owner = 0
    for name, count in (("fit", 15), ("first", 384), ("second", 384)):
        for i in range(count):
            k = str(len(groups))
            groups.append([name, owner + i // 2, False])
            x[k], y[k] = {}, {}
            for side in ("support", "target"):
                a = [[rng.randrange(1001) for _ in range(12)] for _ in range(80)]
                x[k][side] = a
                y[k][side] = [int(sum(q[:2]) + q[8] + rng.randrange(1000) > 2580) for q in a]
        owner += (count + 1) // 2
    return x, y, groups


def point(j, score=1):
    q, r = divmod(j, 24)
    values = tuple(0 for _ in t.p.CREDIT)
    return wave.Entry(q, cases.Comparison(r, 1, 1, 0, 0, values, score))


class GlobalOrder(unittest.TestCase):
    def test_not_six_per_page(self):
        selected = cases.select([point(j, 9 if j >= 378 else 2) for j in range(384)], None)
        self.assertEqual([r.pair for r in selected], list(range(378, 384)))
        self.assertEqual([r.page for r in selected], [15] * 6)
        start = cases.select([point(j) for j in range(383, -1, -1)], None)
        self.assertEqual([r.pair for r in start], list(range(6)))
        with self.assertRaises(ValueError):
            point(384)
        with self.assertRaises(ValueError):
            point(-1)

    def test_count_pairs_not_occurrences(self):
        rows = [(j // 2, None) for j in range(384)]
        examples = [{k: set(range(378, 384)) for k in cases.FIELDS} for _ in range(12)]
        for entry in examples:
            entry["harmful_return"] = {17}
        summary, missing = wave.count(examples, rows)
        self.assertEqual(missing, ["harmful_return"])
        self.assertEqual(summary["harmful_return"], [1, 1])
        self.assertEqual(summary["worse_return"], [6, 3])
        self.assertEqual(wave.count(examples, [(0, None)] * 384)[1], list(cases.FIELDS))


class Reconstruction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.x, cls.y, cls.groups = synthetic()
        cls.inputs = wave.lessons(cls.groups, cls.x, cls.y)
        cls.core, _, cls.programs = t.baseline(cls.inputs)
        cls.dossier = replay.History(cls.x, cls.y)
        cls.fitting = t.fit_articles(cls.inputs["fit"])

    def test_full_first(self):
        scores = wave.LargeWave(self.fitting, self.inputs["first"])
        stage.read_controls.audit(self.x, self.y, self.core)
        books, summary = wave.first_wave(self.programs, scores)
        other = replay.verify_first(self.dossier, self.core, self.groups, summary)
        self.assertEqual(len(books), 12)
        for j in range(12):
            self.assertEqual({z.pair for z in books[j]}, set(range(384)))
            self.assertEqual(other[j], [(z.location(), z.message(), z.regret) for z in books[j]])
            for policy in (None, t.p.INITIAL.select):
                choice = cases.select(books[j], policy)
                second, shown = replay.highest(other[j], policy.encode() if policy else None)
                self.assertEqual(pack(second), pack(cases.receipt(choice)))
                self.assertEqual(pack(shown), pack(cases.message(choice)))

    def test_second_starts_with_a_new_pair(self):
        scores = wave.LargeWave(self.fitting, self.inputs["second"])
        rule = t.p.Rule.parse(dict(t.p.START, rank="27i -1g", restore="51x -3", install="2g 2m"))
        for first in (None, rule):
            menu = t.offers(self.programs, 9, (first,))
            bank, _ = scores.pool(menu, first or t.p.INITIAL)
            prior = (first.export() if first else None,)
            restored, _ = self.dossier.read(self.core, 9, prior)
            self.assertEqual(restored, [(r.location(), r.message(), r.regret) for r in bank])
            self.assertEqual({r.pair for r in bank}, set(range(384)))
            self.assertEqual(any(r.location()[1:] == (2, 1) for r in bank), first is not None)

    def test_wrong_role_or_unseen_journal(self):
        for altered in (self.groups[:-1], [*self.groups, ["title", 0, False]],
                        [self.groups[0], ["second", 0, False], *self.groups[2:]]):
            with self.assertRaises(ValueError):
                wave.lessons(altered, self.x, self.y)
        with self.assertRaises(ValueError):
            wave.lessons(self.groups, self.x, dict(self.y, extra=1))
        with self.assertRaises(ValueError):
            wave.LargeWave(self.fitting, self.inputs["first"][:24])


if __name__ == "__main__":
    unittest.main()
