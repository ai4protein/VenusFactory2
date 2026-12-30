from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import table_review as t


def transitions():
    examples = {
        ("best", "best"): (4, 0, 0),
        ("miss_both", "best"): (2, 81, 0),
        ("best", "harm_accept"): (1, 0, 63),
        ("harm_restore", "miss_offer"): (3, 27, 42),
    }
    rows = []
    for before, after in product(t.STATES, repeat=2):
        amount, x, y = examples.get((before, after), (0, 0, 0))
        rows.append(dict(earlier=before, later=after, n=str(amount),
                         earlier_shortfall=str(x), later_shortfall=str(y)))
    return rows


class TableReview(unittest.TestCase):
    def test_corrected_new_and_persistent(self):
        values, old, new = t.state_counts(transitions())
        self.assertEqual([values[k] for k in t.EDGES], [2, 1, 3, 4])
        self.assertEqual(values["earlier_shortfall"]-values["later_shortfall"], 3)
        self.assertEqual((old["best"], new["best"]), (5, 6))
        self.assertEqual(new["miss_offer"], 3)
        self.assertEqual(t.rate(0, 5), 0)
        self.assertIsNone(t.rate(0, 0))

    def test_empty_cells_and_bad_loss_are_distinguishable(self):
        with self.assertRaisesRegex(ValueError, "incomplete"):
            t.state_counts(transitions()[:-1])
        for field, value in (("earlier_shortfall", "7"), ("n", "-2"), ("later", "worse")):
            rows = transitions()
            rows[0][field] = value
            with self.assertRaises(ValueError):
                t.state_counts(rows)

    def test_missing_or_duplicated_csv_columns(self):
        for raw in (b"h,a,a\nx,2,2\n", b"h,a\nx\n", b"h,a\nx,1,2\n", b"h,a\nx,1\nx,2\n"):
            with self.subTest(data=raw), TemporaryDirectory() as path:
                (Path(path)/"f.csv").write_bytes(raw)
                with patch.object(t, "ROOT", Path(path).resolve()):
                    with self.assertRaises(ValueError):
                        list(t.records("f.csv", {"files": {"f.csv": sha256(raw).hexdigest()}}, "h"))

    def test_exact_file_ownership(self):
        raw = b"h,a\nx,1\n"
        with TemporaryDirectory() as path, patch.object(t, "ROOT", Path(path).resolve()):
            (t.ROOT/"f.csv").write_bytes(raw)
            expected = sha256(raw).hexdigest()
            for prefix in ("", "docs/rsi/adaptive-audit/"):
                fields = {"files": {prefix+"f.csv": expected}}
                self.assertEqual(list(t.records("f.csv", fields, "h")), [{"h": "x", "a": "1"}])
            with self.assertRaisesRegex(ValueError, "checksum"):
                t.checked("f.csv", "0"*64)
            with self.assertRaisesRegex(ValueError, "invalid path"):
                t.checked("../f.csv", expected)

    def test_common_decision_harms_are_stricter_than_suboptimal_changes(self):
        states = Counter(best=96, miss_restore=2, other_accept=3, harm_accept=4)
        report = dict(below=9, loss_total=12, keep_missed=2,
                      install_suboptimal=7, install_harmed=4, restore_suboptimal=0, restore_harmed=0)
        t.reconcile(states, 12, report)
        with self.assertRaisesRegex(ValueError, "state totals"):
            t.reconcile(states, 12, dict(report, install_harmed=7))

    def test_no_implicit_fixture_or_malformed_chain(self):
        with TemporaryDirectory() as path, patch.object(t, "ROOT", Path(path).resolve()):
            with self.assertRaisesRegex(ValueError, "study or fixture"):
                t.review("--fixture", "", "", "")
            (t.ROOT/"SYNTHETIC.txt").write_bytes(b"unknown")
            with self.assertRaisesRegex(ValueError, "study or fixture"):
                t.review("--study", "", "", "")
            with self.assertRaisesRegex(ValueError, "marker"):
                t.review("--fixture", "", "", "")
            (t.ROOT/"SYNTHETIC.txt").write_bytes(b"Artificial fixture. For this test.")
            with self.assertRaisesRegex(ValueError, "pins"):
                t.review("--fixture", "0"*64, "", "0"*64)

    def test_balanced_grid_and_writer_agreement(self):
        matrices, blocks, official = [], [], {}
        for h, c, (i, j) in product(t.ARMS, t.SCORES, t.PAIRS):
            col = {"history": h, "condition": c, "from": str(i), "to": str(j)}
            for x, y in product(t.STATES, repeat=2):
                matrices.append(dict(col, earlier=x, later=y, n=120 if x == y == "best" else 0,
                                     earlier_shortfall=0, later_shortfall=0))
            for b in range(12):
                blocks.append(dict(col, block=b, n=10, earlier_errors=0, later_errors=0,
                                   corrected=0, introduced=0, persistent=0, retained_best=10, gain=0))
            for g in (i, j):
                official[h, "judge", g] = dict(loss_total=0, below=0, keep_missed=0, install_harmed=0,
                                               restore_harmed=0, install_suboptimal=0, restore_suboptimal=0)
        scores = {(h, g, b): Counter() for h, g, b in product(t.ARMS, range(6), range(12))}
        data = t.pair_table(matrices, blocks, official, scores, 2)
        self.assertEqual(len(data), 54)
        self.assertTrue(all(totals["correction_rate"] is None for totals in data.values()))
        self.assertTrue(all(totals["new_error_rate"] == 0 for totals in data.values()))
        with self.assertRaisesRegex(ValueError, "writer grid"):
            t.pair_table(matrices, blocks[:-1], official, scores, 2)
        blocks[-1]["gain"] = 1
        with self.assertRaisesRegex(ValueError, "writer utility"):
            t.pair_table(matrices, blocks, official, scores, 2)
