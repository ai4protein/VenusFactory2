from copy import deepcopy
import unittest

import decision_tracks as t
from test_batch_walk import random_rule
from test_reference_walk import path, questions


def fixture(n=3):
    choices = path()
    reference = t.d.Reference(questions(95, 3))
    observations = t.d.Support(questions(101, n))
    arms = {(0, arm): tuple([choices[0]]+[random_rule(250*i+k) if i != k else None for k in range(4)])
            for i, arm in enumerate(t.book.ARMS)}
    return arms, reference, observations


class CommittedTracks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sample = fixture()
        cls.data = t.generate(0, *cls.sample)
        cls.blob = t.encode(0, cls.data, "8"*64, 12)

    def test_slow(self):
        repeated = t.generate(0, *self.sample, scalar=True)
        self.assertEqual(t.bytes_of(repeated), t.bytes_of(self.data))
        self.assertEqual(repeated.shape, (156, 3, 5, 14))

    def test_load(self):
        loaded = t.decode(self.blob, "8"*64, 0, 3, 12)
        t.np.testing.assert_array_equal(self.data, loaded)
        with self.assertRaises(ValueError):
            loaded[0, 0, 0, 1] = 11
        for change in ({"layout": []}, {"order": []}, {"shape": [156, 3, 5]},
                       {"sha256": "a"*64}, {"payload": self.blob["payload"][:-4]},
                       {"plan": "d"*64}, {"block": 1}, {"pool": 7}):
            with self.assertRaises(ValueError):
                t.decode(self.blob | change, "8"*64, 0, 3, 12)

    def test_detect_illegal(self):
        for pos, turn, column, bad in ((0, 0, 2, -1), (0, 0, 3, 0), (1, 0, 4, 12),
                                       (2, 0, 5, 0), (2, 1, 8, 4), (4, 0, 12, 3),
                                       (0, 1, 13, -1001), (42, 2, 1, 5)):
            values = self.data.copy()
            values[pos, 0, turn, column] = bad
            with self.assertRaises(ValueError):
                t.check(values, 3, 12)

    def test_sharing(self):
        summary = dict(series=[dict(block=b, arm=h, offers=[None]*5)
                               for b in range(12) for h in t.book.ARMS])
        self.assertEqual(len(t.programs(summary)), 36)
        altered = deepcopy(summary)
        altered["series"][0]["offers"][0] = random_rule(87).export()
        with self.assertRaises(ValueError):
            t.programs(altered)
        altered = deepcopy(summary)
        altered["series"][2]["arm"] = "matched"
        with self.assertRaises(ValueError):
            t.programs(altered)


if __name__ == "__main__":
    unittest.main()
