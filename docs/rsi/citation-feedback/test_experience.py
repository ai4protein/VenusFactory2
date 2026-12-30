"""Synthetic feedback and conditioning tests."""

from unittest import TestCase

from experience import Wave, coded, feedback, shape
from test_succession import new
from test_trial import invented
from transport import pack
from trial import INITIAL


def example(data):
    wave = dict(learn=[[0, 1], [2, 3], [4, 5], [6, 7]], assess=[8, 9, 10])
    return tuple(Wave(data, wave, v) for v in (False, True))


class Journal(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = invented()
        cls.pair = example(cls.data)

    def test_omission(self):
        self.assertEqual(feedback(None, "absent", []), shape())
        self.assertEqual(feedback(None, "absent", [None, new(1)]), shape())
        with self.assertRaises(ValueError):
            feedback(None, "unknown", [])

    def test_registered_arms(self):
        pair = self.pair
        revs = [new(1), new(2), None]
        seen = []
        for arm in ("matched", "reassigned", "absent"):
            info = feedback(pair, arm, revs)
            self.assertEqual(len(pack(coded(info))), len(pack(coded(shape()))))
            if arm != "absent":
                for k in (0, 3):
                    self.assertEqual(sum(a[0] for a in info["actions"][k : k + 3]), 3 * 24)
                    self.assertEqual(sum(a[0] for a in info["bins"][2 * k : 2 * k + 3]), 3 * 24)
                    for x in info["actions"][k : k + 3]:
                        self.assertGreaterEqual(x[0], x[1])
                        self.assertGreaterEqual(x[1], x[2])
                self.assertEqual(sum(info["path"][:4]), 9)
                self.assertEqual(info["path"][3], 3)
            seen.append(pack(info))
        self.assertEqual(len(set(seen)), 3)

    def test_permutation_equivalence(self):
        data = self.data
        shuffled = {}
        for ids in ([0, 1], [2, 3], [4, 5], [6, 7], [8, 9, 10]):
            for src, j in zip(ids, ids[1:] + ids[:1], strict=True):
                shuffled[src] = (*data[src][:3], data[j][3])
        altered = example(shuffled)
        for seq in ([], [new(1), new(2), None]):
            self.assertEqual(feedback(altered, "matched", seq), feedback(self.pair, "reassigned", seq))

    def test_new_data(self):
        baseline = feedback(self.pair, "matched", [])
        self.assertEqual(baseline["utility"][1], baseline["utility"][4])
        self.assertEqual(baseline["gate"][0], baseline["gate"][2])
        drift = {k: (*v[:3], ((0,) * 4,) * 8) if k >= 8 else v for k, v in self.data.items()}
        next_pair = example(drift)
        self.assertEqual(self.pair[0].evaluate(INITIAL).card, next_pair[0].evaluate(INITIAL).card)
        self.assertNotEqual(feedback(next_pair, "matched", []), baseline)
        self.assertEqual(feedback(next_pair, "absent", []), feedback(self.pair, "absent", []))
