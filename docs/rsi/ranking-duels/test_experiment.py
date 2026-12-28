import unittest
from random import Random

import effects as e
import experiment as x


def dataset(seed):
    rng = Random(seed)
    def pool():
        ranks = [rng.sample(range(8), 8) for _ in range(6)]
        return [list(row)+[rng.randrange(2)] for row in zip(*ranks)]
    return [[[pool() for _ in range(n)] for n in (4, 3, 3, 5, 5)] for _ in range(8)]


class TestExperiment(unittest.TestCase):
    def test_hiding(self):
        data = dataset(91)[0][3]
        for arm in x.LIVE:
            a, s = x.run(data, x.Learner(), arm)
            changed = [[[*row[:-1], row[-1] ^ (j not in r["read"])]
                        for j, row in enumerate(pool)] for pool, r in zip(data, a)]
            b, t = x.run(changed, x.Learner(), arm)
            self.assertEqual(s, t)
            for r, q in zip(a, b):
                r.pop("app")
                q.pop("app")
                self.assertEqual(r, q)

    def test_history(self):
        data = [p for stream in dataset(75) for p in stream[2]]
        rows, s = x.run(data, x.Learner(), "always")
        m = s.memory
        self.assertGreater(len(m.records), 3)
        self.assertEqual(len(m.records), sum(r["probe"] for r in rows))
        kept = x.alternate(m, "drop_errors", "calendar", 0)
        for i in range(32):
            other = x.alternate(m, f"del{i}", "calendar", 0)
            for action in "HAR":
                def count(memory):
                    return sum(("H" if p.held else p.move) == action for p in memory.records)
                self.assertEqual(count(other), count(kept))
        rotated = x.alternate(m, "rotate", "blocks", 0)
        for i, r in enumerate(rotated.records):
            self.assertEqual(r.outcome, m.records[i-1].outcome)
            self.assertEqual(r.prior_cue, m.records[i].prior_cue)
        frozen, new = x.run(data, s, "full", freeze=True, matched=True)
        self.assertIs(new.memory, m)
        self.assertTrue(all(not row["probe"] for row in frozen[1::2]))

    def test_panel(self):
        data = dataset(1188)
        trained = x.train(data)
        streams = [x.analyze("calendar", data, trained, i) for i in range(8)]
        result = e.summarize(streams)
        self.assertEqual(result["paid"]["den"], [5]*8)
        self.assertEqual(result["terminal"]["den"], [2]*8)
        self.assertEqual(result["criteria"], e.check_screen.tally(streams))
        for s in streams:
            self.assertEqual(len(s["checkpoints"]), 5)
            for wave in s["challenge"].values():
                for arm in wave.values():
                    self.assertFalse(arm[-1]["probe"])
                    self.assertTrue(all(len(set(r["read"])) == 2 for r in arm))
        with self.assertRaises(ValueError):
            e.summarize(streams[:7])

    def test_bootstrap(self):
        z = [-3, -2, 0, 1, 0, 1, 2, 5]
        r = Random(77139)
        values = sorted(sum(z[r.randint(0, 7)] for _ in range(8))/128 for _ in range(20000))
        b = e.effect(z, [8]*8, 2)
        self.assertEqual((b["estimate"], b["lo"], b["hi"]),
                         (sum(z)/128, values[500], values[19499]))

    def test_reject(self):
        with self.assertRaises(ValueError):
            x.split([[j]*6+[2] for j in range(8)])
        with self.assertRaises(ValueError):
            x.split([[j]*7+[0] for j in range(8)])
        with self.assertRaises(ValueError):
            x.sources("future")
