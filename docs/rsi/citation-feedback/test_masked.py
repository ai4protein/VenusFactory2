"""Negative and metamorphic tests of the extraction and disclosure boundary."""

from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from masked import assignment, chunks, labels, valid
from open_keys import collect, verify
from project_mask import project
from transport import digest, pack


class Allocation(TestCase):
    def test_allocations(self):
        for n, m in [(84, 128), (140, 191), (400, 202)]:
            x = list(range(n))
            y = list(range(n, n + m))
            order = assignment(x, y)
            self.assertEqual(order, assignment(x[::-1], y[::-1]))
            self.assertEqual(len(labels(order)), n + m)
            self.assertEqual(set(labels(order)), set(x + y))
            self.assertEqual(len(order["fit"]), 20)
            self.assertEqual(len(order["target"]), m - 24)
            self.assertEqual(list(map(len, order["support"])), [6] * 4)
            for w in order["waves"]:
                self.assertGreaterEqual(len(w["assess"]), 8)
                self.assertEqual(len(w["learn"]), 4)
                t = list(map(len, w["learn"]))
                self.assertTrue(2 <= min(t) == max(t) <= 4)
        for n, m in [(83, 128), (84, 127)]:
            with self.assertRaises(ValueError):
                assignment(list(range(n)), list(range(n, n + m)))
        with self.assertRaises(ValueError):
            assignment(list(range(87)), list(range(129)))

    def test_no_identifiers_in_features(self):
        class R:
            records = [0, 1]

        item = {"papers": [[i, list(range(1, 9))] for i in [0, 1]]}
        matrix = [[[0] * 12 for _ in range(14)] for _ in range(8)]
        matrix[0][1][2] = 1000000
        private = dict(markers=["private"], matrix=["unselected"] + matrix, authors=["excluded"])
        with patch("project_mask.read_design", return_value=private):
            pair = project(item, R(), [None, None])
        self.assertEqual(pair, [matrix, matrix])
        valid(pair, [14, 14])
        self.assertNotIn(b"private", pack(pair))
        self.assertNotIn(b"excluded", pack(pair))
        self.assertNotIn(b"unselected", pack(pair))
        rows = list(chunks(1, [(1, pair), (2, pair)], len(pack([1, pair]))))
        self.assertEqual(
            rows,
            [("late_matrix_001.jsonl", pack([1, pair])), ("late_matrix_002.jsonl", pack([2, pair]))],
        )
        for bad in (1000001, True, -1, 999999):
            pair[0][0][1][2] = bad
            with self.assertRaises(ValueError):
                valid(pair, [14, 14])


def demo():
    keys = {i: dict(positions=list(range(10)), nonce=digest(str(i).encode())) for i in range(4)}
    receipts = {i: dict(seal=digest(pack(k)), contexts=10, candidates=30) for i, k in keys.items()}
    groups = {
        j: dict(group=j, phase=1, papers=[[2 * j + k, [5, 4, 3, 6, 7, 8, 2, 9]] for k in range(2)])
        for j in [0, 1]
    }
    return keys, ({0: "support", 1: "target"}, groups, receipts)


class Opening(TestCase):
    def test_partial(self):
        keys, d = demo()
        first = collect(1, keys.__getitem__, d)
        seen = verify(1, first, d)
        self.assertEqual(len(seen[0][1]), 8)
        self.assertEqual(len(seen[1][0]), 8)
        self.assertEqual(seen[1][1], (5, 4, 3, 6))
        self.assertNotIn(keys[3]["nonce"].encode(), pack(first))
        calls = []
        last = collect(2, lambda i: calls.append(i) or keys[i], d)
        self.assertEqual(calls, [3])
        self.assertEqual(verify(2, last, d, first)[1][1], (5, 4, 3, 6, 7, 8, 2, 9))
        keys[3]["positions"][7] = 18
        with self.assertRaises(ValueError):
            collect(1, keys.__getitem__, d)
        d[2][3]["seal"] = digest(pack(keys[3]))
        self.assertEqual(first, collect(1, keys.__getitem__, d))
        with self.assertRaises(ValueError):
            verify(2, last, d, first)
        self.assertNotEqual(last, collect(2, keys.__getitem__, d))

    def test_tamper(self):
        keys, d = demo()
        first = collect(1, keys.__getitem__, d)
        last = collect(2, keys.__getitem__, d)
        for bad in (keys[3], [1, 2, 3, 4, 5], [1, 1, 2, 3], [1, False, 2, 3], [2, 4, 5, 30]):
            attempt = deepcopy(first)
            attempt[-1][-1] = bad
            with self.assertRaises(ValueError):
                verify(1, attempt, d)
        first[-1][-1] = [1, 3, 4, 5]
        with self.assertRaises(ValueError):
            verify(2, last, d, first)
        with self.assertRaises(ValueError):
            verify(1, first[::-1], d)

    def test_early(self):
        keys, d = demo()
        for j, g in d[1].items():
            g["phase"] = 0
            d[0][j] = "learn"
        early = collect(0, keys.__getitem__, d)
        self.assertEqual(len(early), 4)
        self.assertEqual(verify(0, early, d)[1][1], (5, 4, 3, 6, 7, 8, 2, 9))
        with self.assertRaises(ValueError):
            collect(1, keys.__getitem__, d)
