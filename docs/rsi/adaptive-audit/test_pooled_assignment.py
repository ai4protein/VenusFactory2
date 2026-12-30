from copy import deepcopy
import unittest

import pooled_assignment as a
from test_capacity import group


def groups(start=0, early=60, late=144):
    return [group("source"+str(i), start+i*36, 36 if i < early else 0,
                  0 if i < early else 36, i % 2 == 0) for i in range(early+late)]


def count_grid(rows):
    return a.measure(rows, {"flow": {"eligible": len(rows)*36}})


class PooledAllocation(unittest.TestCase):
    def test_agreement_in_original_frame(self):
        data = groups()
        spec = count_grid(data)
        base = a.c.measure(data, {"flow": {"eligible": len(data)*36}})
        self.assertEqual(spec["alternatives"], base["alternatives"])
        self.assertEqual(a.choose(spec["alternatives"]), (3, "primary"))
        self.assertEqual(a.fingerprint()["slots"], 7560000)

    def test_new_range(self):
        data = groups(7500000)
        spec = count_grid(data)
        self.assertEqual(a.choose(spec["alternatives"]), (3, "primary"))
        chosen, _ = a.c.sample(data, 36, 60)
        rows = a.place(chosen)
        design = spec["alternatives"][3]
        a.validate(rows, design)
        self.assertTrue(all(s >= 7500000 for row in rows for p in row["panels"] for s in p))
        for value in (7560000, -1, False, rows[1]["panels"][0][0]):
            wrong = deepcopy(rows)
            wrong[0]["panels"][0][0] = value
            with self.assertRaises(ValueError):
                a.validate(wrong, design)
        rows[1]["prior"] = not rows[1]["prior"]
        with self.assertRaises(ValueError):
            a.validate(rows, design)

    def test_insufficient(self):
        tiny = count_grid(groups(2550000, 25, 50))
        with self.assertRaisesRegex(ValueError, "insufficient"):
            a.choose(tiny["alternatives"])

    def test_overlap_across_waves(self):
        original = group("old", 0, 24, 0)
        incoming = group("new", 2520000, 0, 24)
        incoming[-1][0][-1] = original[-1][0][-1]
        found, skip = a.c.sample([original, incoming], 24, 1)
        self.assertFalse(found["teach"])
        self.assertEqual(skip, {"teach_authors": 1})

    def test_repeated_slots(self):
        data = groups(2520000, 2, 1)
        data[0][-1][0][0] = data[1][-1][1][0]
        with self.assertRaises(ValueError):
            a.check(data)
        data[0][-1][0][0] = 7560000
        with self.assertRaises(ValueError):
            a.check(data)


if __name__ == "__main__":
    unittest.main()
