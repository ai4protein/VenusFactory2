from collections import defaultdict
from itertools import product
import unittest

import corrections as c
from test_decision_tracks import fixture
from test_reference_walk import questions

np = c.np


def state(values, act):
    if values[act] == max(values):
        return "best"
    if act == 0:
        better = [i for i in (1, 2) if values[i] > values[0]]
        return {(1, 2): "miss_both", (1,): "miss_offer", (2,): "miss_restore"}[tuple(better)]
    return ("harm" if values[act] < values[0] else "other")+("_accept" if act == 1 else "_restore")


class Revisions(unittest.TestCase):
    def test_no_existing_artifact_can_be_modified(self):
        for event in ("os.remove", "os.rmdir", "os.rename", "os.truncate", "os.symlink"):
            with self.assertRaises(PermissionError):
                c.protect_existing(event, ())
        for file in (c.FINAL, c.a.OPEN, c.a.WRITING, c.a.FINAL, c.PLAN):
            with self.assertRaises(PermissionError):
                c.protect_existing("open", (file, "wb", c.os.O_WRONLY | c.os.O_TRUNC))
        with self.assertRaises(ValueError):
            c.require_absent((c.ROOT/"corrections.py",))
        c.protect_existing("open", (c.PLAN, "xb", c.os.O_WRONLY | c.os.O_CREAT | c.os.O_EXCL))

    def test_partition_with_missing_options_and_ties(self):
        cases = [(m, i) for m in product(range(1, 5), range(-1, 5), range(-1, 5))
                 for i in range(3) if m[i] >= 0]
        values = np.array([m for m, _ in cases])
        choices = np.array([i for _, i in cases])
        keys, gaps = c.classify(values, choices)
        self.assertEqual(set(keys.tolist()), set(range(8)))
        for (m, i), k, delta in zip(cases, keys, gaps, strict=True):
            self.assertEqual(c.STATES[k], state(m, i))
            self.assertEqual(delta, max(m)-m[i])

    def test_forbidden_choice(self):
        with self.assertRaises(ValueError):
            c.classify(np.array([[1, 2, -1]]), np.array([2]))

    def test_postdecision_flags_match_rule(self):
        rng = np.random.default_rng(7174)
        raw = rng.integers(1, 13, (17, 5, 3), dtype=np.int64)
        values = rng.integers(1, 2500, (17, 5, 3), dtype=np.int64)
        action = rng.integers(3, size=(17, 5), dtype=np.int64)
        expected = defaultdict(lambda: np.zeros((5, 4), dtype=np.int64))
        for j, step in product(range(17), range(5)):
            chosen = int(action[j, step])
            what = 1+(step % 2)
            if what != chosen and j % 3 == 0:
                raw[j, step, what] = 0
                values[j, step, what] = -1
            before = tuple(c.p.RECIPROCAL[x] if x else None for x in raw[j, step])
            after = tuple(int(x) if x >= 0 else None for x in values[j, step])
            for i in (1, 2):
                if before[i] is None:
                    continue
                early = bool(c.p.outcomes(before, chosen, i)[-1])
                held = bool(c.p.outcomes(after, chosen, i)[-1])
                key = "accept" if i == 1 else "restore", int(chosen == i)
                expected[key][step, 2*int(not early)+int(not held)] += 1
        for variant, made, actual in c.flags(values, action, raw):
            np.testing.assert_array_equal(expected[variant, made], actual)

    def test_corrections_net_out(self):
        old = np.array([[0, 1, 3, 0]])
        new = np.array([[0, 0, 4, 6]])
        a = np.array([[0, 3, 2, 0]])
        b = np.array([[0, 0, 1, 4]])
        counts, line = c.transitions((old, a, 8-a), (new, b, 8-b))
        self.assertEqual(line, (4, 2, 2, 1, 1, 1, 1, 0))
        self.assertEqual(tuple(counts[3, 4]), (1, 2, 1))
        with self.assertRaises(ValueError):
            c.transitions((old, a, 8-a), (new, b, 9-b))

    def test_complete_artificial_tables(self):
        choices, ref, bank = fixture(3)
        path = c.t.generate(0, choices, ref, bank)
        held = c.Endpoint(questions(321, 3))
        values, totals, _ = c.out.assigned(choices, 0, ref, held, path)
        counts = defaultdict(lambda: np.zeros((8, 8, 3), dtype=np.int64))
        evidence = defaultdict(lambda: np.zeros(4, dtype=np.int64))
        blocks = []
        for b in range(12):
            arms = {(b, name): values for (_, name), values in choices.items()}
            c.collect(b, path, arms, ref, held, values, totals, counts, blocks, evidence)
        tables = c.build(counts, blocks, evidence, 3)
        self.assertEqual([v.count(b"\n")-1 for v in tables.values()], [3456, 648, 1260])
        self.assertTrue(all(v.shape == (8, 8, 3) for v in counts.values()))
        self.assertEqual(sum(evidence["matched", "aligned", "judge", 1, 1, "restore", 0]), 0)
