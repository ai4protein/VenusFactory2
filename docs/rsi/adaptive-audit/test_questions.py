"""Synthetic disjointness, tamper and numerical checks without any corpus input."""
from copy import deepcopy
import random
import unittest

import numeric_questions as q


def fixture(n):
    rng = random.Random(1230)
    words = "results documents search publication many high higher cities ordinary running match".split()
    records = {}
    for i in range(n):
        doc = rng.choices(words, k=3+i%7)
        major = rng.choices(words, k=i%16)
        minor = rng.choices(words, k=6+i%7)
        records[i] = (doc, [major, minor])
    return dict(panels=[list(range(s, s+12)) for s in range(0, n, 12)], stage="evaluate"), records


class Questions(unittest.TestCase):
    def test_scalar(self):
        for n in (24, 36):
            row, data = fixture(n)
            for phase in q.PHASES:
                args = phase, 2, row, data, "a"*64, "1"*64
                live = q.one(*args, False)
                rebuilt = q.one(*args, True)
                self.assertEqual(q.pack(live), q.pack(rebuilt))
                q.check_rows(phase, [live], n)

    def test_disjoint_queries(self):
        for n in (24, 36):
            row, _ = fixture(n)
            groups = q.schedule(n)
            known = set()
            for label, (side, start, end) in groups.items():
                p = row["panels"][side]
                seq = q.shuffle("1"*64, "a", 0, side, "query")
                selected = {p[i] for i in seq[start:end]}
                self.assertTrue(known.isdisjoint(selected))
                known.update(selected)
                if label == "held":
                    self.assertEqual(selected, set(range(n-12, n)))
            self.assertEqual(len(known), 29 if n == 36 else 24)

    def test_correct_index(self):
        panel = [([str(i), str(i), str(i)], [[str(i)]*6, []]) for i in range(12)]
        for seq in range(12):
            truth, matrix = q.example(panel, (4, 0, seq), "5"*64, "e"*64, True)
            self.assertEqual([i for i, v in enumerate(matrix) if v[1] > 0], [truth])

    def test_reject_tampering(self):
        row, data = fixture(36)
        live = q.one("support", 100, row, data, "a"*64, "b"*64, False)
        for v in (12, True, -1, 1.1):
            obj = deepcopy(live)
            obj["audit"][0][0] = v
            with self.assertRaises(ValueError):
                q.check_rows("support", [obj], 36)
        for v in (-1, True, 2_000_000, 1.1):
            obj = deepcopy(live)
            obj["audit"][0][1][0][0] = v
            with self.assertRaises(ValueError):
                q.check_rows("support", [obj], 36)
        with self.assertRaises(ValueError):
            q.check_rows("fit", [live], 36)
        with self.assertRaises(ValueError):
            q.check_rows("endpoint", [live], 36)
        with self.assertRaises(ValueError):
            q.check_rows("support", [live], 24)

    def test_slots(self):
        a, va = fixture(24)
        a["stage"] = "wave3"
        b, vb = fixture(24)
        inputs = dict(design={"papers": 24}, rows=[a, b])
        for phase, expected in (("wave3", [0]), ("support", [1]), ("endpoint", [1])):
            blobs = list(q.build(inputs, va if phase == "wave3" else vb, phase, "0"*64, "a"*64, False))
            self.assertEqual(len(blobs), 1)
            self.assertEqual(blobs[0][1]["ids"], expected)
        with self.assertRaises(ValueError):
            q.shard("endpoint", 8)
        with self.assertRaises(ValueError):
            q.shuffle("bad", 0)

    def test_access(self):
        for p in (q.ROOT.parent / "journal-generalization/outcomes.json",
                  q.ROOT / "writer_archive.json", q.ROOT / "questions_endpoint_00.json"):
            with self.assertRaises(PermissionError):
                q.isolate("open", (p,))
        with self.assertRaises(PermissionError):
            q.isolate("subprocess.Popen", ())


if __name__ == "__main__":
    unittest.main()
