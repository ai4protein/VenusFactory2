"""Tests operate only on invented inputs. No title, metadata or private opening is read."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import journal_blind as b
import scale_features as f
import journal_capacity as c

PIN = "f" * 64


def fake(k):
    return f"{k:064x}"


def make(stage="early", n=628):
    keys = {}
    mat = {}
    rows = []
    for i, (j, s, k) in enumerate(f.addresses(n, stage)):
        nonce = fake(i)
        idx = 11 - k
        rows.append([j, s, k, idx, nonce])
        keys[j, s, k] = f.bind(PIN, j, s, k, idx, nonce)
        mat[j] = (list(range(8)), list(range(9)))
    manifest = dict(size=n, plan=PIN)
    item = dict(phase=stage, rows=rows, plan=PIN)
    return item, (manifest, mat, keys)


class Scope(unittest.TestCase):
    def test_calendar(self):
        for n in (628, 661, 820):
            by = {k: set(f.addresses(n, k)) for k in f.STAGES}
            self.assertEqual(len(set.union(*by.values())), n * 17)
            self.assertEqual(sum(map(len, by.values())), n * 17)
            self.assertEqual(set(range(404)), {j for j, s, k in by["early"]})
            self.assertEqual(set(range(404, 500)), {j for j, s, k in by["teacher"]})
            self.assertEqual(by["unused"], {(j, 1, 4) for j in range(524)})
            self.assertEqual(by["extra"], {(j, 1, 4) for j in range(524, n)})
            self.assertEqual(by["test"], {(j, 1, k) for j in range(524, n) for k in range(5, 9)})
            self.assertEqual(len(by["support"]), 24 * 16 + (n - 524) * 12)
            self.assertFalse(by["support"] & by["test"])
            self.assertEqual([j for p, ids in b.shards(n) for j in ids], list(range(n)))

    def test_charge(self):
        item, m = make()
        x, y = c.inputs("early", item, m)
        self.assertEqual(len(x), 404)
        self.assertEqual(x[1][1], [0, 1, 2, 3, 5, 6, 7, 8])
        self.assertEqual(y[0][1], [11, 10, 9, 8, 6, 5, 4, 3])
        for kind in ("support", "teacher"):
            data, mm = make(kind)
            xx, yy = c.inputs(kind, data, mm)
            self.assertNotIn(4, xx[next(iter(xx))][1])
            if kind == "support":
                self.assertEqual(len(yy[523][1]), 8)
                self.assertEqual(len(yy[524][1]), 4)
                self.assertEqual(xx[524][1][4:], [None] * 4)
                self.assertEqual(xx[523][1][4:], [5, 6, 7, 8])
            with self.assertRaises(ValueError):
                c.inputs("early", data, mm)

    def test_permutation_is_independent_of_heading_order(self):
        rec = [
            ([f"word{i}", "word", "j"], ([f"word{i}", "more", "good", "night"], ["a", "b"]))
            for i in range(12)
        ]
        order = list(range(12))
        direct = f.score(rec, order, 1)
        reverse = f.score(rec, order[::-1], 1)
        self.assertEqual(len(reverse), 9)
        for i in range(9):
            self.assertEqual(direct[i], reverse[i][::-1])
        self.assertEqual(f.score(rec, order, 0), direct[:8])
        for bad in ([0] * 12, [False, *order[1:]], order[:-1], order + [0]):
            with self.assertRaises(ValueError):
                f.score(rec, bad, 0)

    def test_authentication(self):
        item, m = make("teacher")
        for key, value in enumerate([True, True, False, True, "F" * 64]):
            z = deepcopy(item)
            z["rows"][0][key] = value
            with self.assertRaises(ValueError):
                c.inputs("teacher", z, m)
        for rows in (item["rows"][1:], item["rows"][::-1], item["rows"] + [item["rows"][0]]):
            with self.assertRaises(ValueError):
                c.inputs("teacher", dict(item, rows=rows), m)
        with self.assertRaises(ValueError):
            c.inputs("teacher", dict(item, hidden=True), m)
        j, s, k, idx, nonce = item["rows"][0]
        self.assertEqual(
            len(
                {
                    f.bind(PIN, j, s, k, idx, nonce),
                    f.bind(PIN, j, s, k, idx, fake(2)),
                    f.bind(PIN, j, s, k, 0, nonce),
                    f.bind(PIN, j, s, k + 1, idx, nonce),
                    f.bind(PIN, j, s + 1, k, idx, nonce),
                    f.bind(PIN, j + 1, s, k, idx, nonce),
                    f.bind(fake(3), j, s, k, idx, nonce),
                }
            ),
            7,
        )
        with self.assertRaises(ValueError):
            f.decode(PIN, "unused", [], {}, 628)

    def test_bad_numbers(self):
        valid = [[0] * 12 for i in range(12)]
        f.check_matrix(valid)
        record = dict(
            j=3,
            commitments=[[fake(i + z * 10) for i in range(n)] for z, n in enumerate([8, 9])],
            matrices=[[valid] * 8, [valid] * 9],
        )
        self.assertEqual(b.validate(record, 3, {}), record["matrices"])
        for bad in (
            dict(record, other=0),
            dict(record, j=True),
            dict(record, matrices=[[valid] * 8] * 2),
        ):
            with self.assertRaises(ValueError):
                b.validate(bad, 3, {})
        for invalid in (-1, True, 0.0, 1, f.SCALE + 1):
            bad = deepcopy(valid)
            bad[0][0] = invalid
            with self.assertRaises(ValueError):
                f.check_matrix(bad)

    def test_position_bound_to_current_plan(self):
        item, data = make("support", 661)
        manifest, arrays, commitments = data
        self.assertEqual(len(item["rows"]), 2028)
        with self.assertRaises(ValueError):
            c.inputs(
                "support",
                dict(item, plan=fake(41)),
                (dict(manifest, plan=fake(41)), arrays, commitments),
            )
        selected, truth = c.inputs("support", item, data)
        self.assertEqual(len(selected), 161)
        self.assertTrue(
            all(len(truth[j][1]) == 4 and selected[j][1][4:] == [None] * 4 for j in range(524, 661))
        )

    def test_new_ledger(self):
        self.assertNotEqual(b.ROOT, b.a.source.PRIOR)
        self.assertTrue(all(p.parent == b.ROOT for p, _ in b.shards(661)))
        self.assertFalse(b.PRIVATE.is_relative_to(b.a.source.second.PRIVATE))
        for name in f.STAGES:
            self.assertTrue(b.labels(name).is_relative_to(b.PRIVATE))
            self.assertFalse(b.labels(name).is_relative_to(b.ROOT))

    def test_exclusive(self):
        with TemporaryDirectory() as temporary:
            p = Path(temporary).resolve()
            d = p / "session"
            with patch.multiple(b, PRIVATE=p, DRAWS=d, ORDER=d / "order.json"):
                b.randomize(628, PIN)
                orders, bindings = b.bindings(628, PIN)
                self.assertEqual(len(bindings), 628 * 17)
                self.assertEqual(len(orders), 628)
                with self.assertRaises(FileExistsError):
                    b.randomize(628, PIN)
                with self.assertRaises(ValueError):
                    b.bindings(628, fake(1))
                with (d / "unexpected").open("xb"):
                    pass
                with self.assertRaises(ValueError):
                    b.bindings(628, PIN)


if __name__ == "__main__":
    unittest.main()
