"""Synthetic source and receipt fixtures only. No production evaluator calls."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from scripts.evidence_lab import check_operator_panel as audit
from scripts.evidence_lab import operator_panel as main


class RankingTests(TestCase):
    def test_explicit_hash_ties_and_boundary(self):
        for scores, expected in (
            ([1] * 100, [1, 1, 1, 1, 1]),
            ([10]*10 + [0]*90, [1, 1, 1, 0, 0]),
            (list(range(100, 91, -1)) + [0]*91, [1, 0, 0, 1, 0]),
            (list(range(100, 0, -1)), [0, 0, 0, 0, 0]),
        ):
            counts = Counter()
            self.assertEqual(audit._rank(scores, counts), list(range(100)))
            self.assertEqual([counts[k] for k in audit.TIES], expected)

    def test_nontrivial_fusion(self):
        vectors = [(i, -i, i, i, -i, -i, i, -i) for i in range(100)]
        counts = [Counter() for _ in range(16)]
        computed = audit._orders(vectors, counts)
        ascending, descending = list(range(10)), list(range(99, 89, -1))
        self.assertEqual(computed[:8], [descending, ascending, descending, descending,
                                        ascending, ascending, descending, ascending])
        self.assertEqual(computed[9:11], [descending, ascending])
        # For opposing methods, the equal sums at positions i and 99-i are
        # resolved toward the earlier paper. Four and four gives the same order.
        alternating = [0, 99, 1, 98, 2, 97, 3, 96, 4, 95]
        for j in (8, 11, 12, 13, 15):
            self.assertEqual(computed[j], alternating)
        expected = sorted(range(100), key=lambda i: -(2*(10**9//(61+i))+10**9//(160-i)))[:10]
        self.assertEqual(computed[14], expected)
        self.assertEqual(counts[8]["first"], 1)
        self.assertEqual(counts[8]["cutoff"], 0)
        self.assertEqual(counts[2]["any"], 0)


class ReceiptTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.titles = {str(i): f"unique {i}" for i in range(1, 606)}
        ids = sorted(self.titles, key=lambda x: sha256(f"vf-operator-split-v1|{x}".encode()).digest())
        self.labels = {p: {audit.TOPICS[0]} for p in ids}
        self.labels[ids[-1]] = set()
        self.titles[ids[-2]] = self.titles[ids[-3]]
        self.labels[ids[-2]] = set()
        # A single training title leaves no terms with support >= 2, so every
        # ranking must follow hash order. Five marked articles in the second
        # pool test mixed labels, including a label outside the top ten.
        for p in ids[101:106]+ids[111:112]:
            self.labels[p] = {audit.TOPICS[0], audit.TOPICS[2]}
        for p in ids[301:311]:
            self.labels[p] = {audit.TOPICS[1]}
        for context in (
            patch.object(audit, "ROOT", self.root),
            patch.object(audit, "N_TRAIN", 1),
            patch.object(main, "TRAIN", 1),
            patch.object(main, "_titles", return_value=(self.titles, {"sample": True})),
            patch.object(main, "_labels", return_value=self.labels),
            patch.object(main, "_panel", side_effect=AssertionError),
            patch.object(main, "_top_ten", side_effect=AssertionError),
            patch.object(main, "_seal", side_effect=AssertionError),
        ):
            context.start()
            self.addCleanup(context.stop)
        self.inputs = audit._prepare(self.root)
        self.panel = dict(meta=self.inputs[0], rows=[
            dict(topic=i+1, reviews=[[[0]*16 for _ in range(3)] for _ in range(10)])
            for i in range(2)])
        for row in self.panel["rows"]:
            row["reviews"][0] = [[10000]*16 for _ in range(3)]
        self.panel["rows"][0]["reviews"][2][1] = [5000]*16
        self.panel["rows"][1]["reviews"][0][0] = [0]*16
        self.panel["rows"][1]["reviews"][1][0] = [10000]*16
        self.lock = self.root/audit.DIR/"frozen.json"
        self.files = {}
        for name in audit.NEEDED | {"extra.py"}:
            path = self.root/name
            path.parent.mkdir(parents=True, exist_ok=True)
            data = json.dumps(self.panel["meta"]).encode() if name.endswith("inventory.json") else b"fixture"
            path.write_bytes(data)
            self.files[name] = sha256(data).hexdigest()
        self.write_lock(self.files)

    def write_lock(self, obj):
        self.lock.write_text(json.dumps(obj), encoding="utf8")

    def test_verified_totals_and_full_ties(self):
        summary = audit.verify(self.root, self.panel)
        self.assertEqual((summary["groups"], summary["pool_queries"], summary["checked_cells"]),
                         (2, 60, 960))
        self.assertEqual(tuple(summary["ties"]), audit.METHODS)
        for name in audit.METHODS[:8]:
            for value in summary["ties"][name].values():
                self.assertEqual(value, dict(count=60, fraction=1))
        # The fusion sees the deterministic ranks, which already break raw ties.
        for name in audit.METHODS[8:]:
            for value in summary["ties"][name].values():
                self.assertEqual(value, dict(count=0, fraction=0))

    def test_rejects_changed_credit_and_transposed_rows(self):
        for wrong in (4000, 5000.0, False):
            panel = deepcopy(self.panel)
            panel["rows"][0]["reviews"][2][1][6] = wrong
            with self.assertRaisesRegex(ValueError, "group 1"):
                audit.verify(self.root, panel)
        self.panel["rows"].reverse()
        with self.assertRaisesRegex(ValueError, "group 1"):
            audit.verify(self.root, self.panel)

    def test_reconstructs_hash_order_and_metadata(self):
        meta, train, held, titles, labels = self.inputs
        for value in ((meta, train, held[::-1], titles, labels),
                      (meta, held[:1], train+held[1:], titles, labels)):
            with patch.object(audit, "_prepare", return_value=value), self.assertRaisesRegex(
                    ValueError, "hash order"):
                audit.verify(self.root, self.panel)
        with self.assertRaisesRegex(ValueError, "Cohort fields"):
            audit._partition(dict(meta, title_count=0), train, held, titles, labels)
        changed = deepcopy(self.panel)
        changed["meta"]["remainder"] = 42
        with self.assertRaisesRegex(ValueError, "panel inventory"):
            audit.verify(self.root, changed)
        self.labels[held[0]] = {audit.TOPICS[1]}
        with self.assertRaisesRegex(ValueError, "source inventory"):
            audit.verify(self.root, self.panel)

    def test_malformed_or_incomplete_frozen_receipts(self):
        with patch.object(audit, "_prepare", side_effect=AssertionError):
            for path in ("../x", "d:/x", "/outside", "a\\b", "./x"):
                self.write_lock({**self.files, path: self.files["extra.py"]})
                with self.assertRaisesRegex(ValueError, "Invalid frozen path"):
                    audit.verify(self.root, self.panel)
            self.write_lock({})
            with self.assertRaisesRegex(ValueError, "Incomplete freeze"):
                audit.verify(self.root, self.panel)
            self.lock.write_bytes(b'{"d":0,"d":1}')
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                audit.verify(self.root, self.panel)
            self.write_lock(self.files)
            (self.root/"extra.py").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "Frozen file changed"):
                audit.verify(self.root, self.panel)
            self.lock.unlink()
            with self.assertRaisesRegex(ValueError, "Missing frozen"):
                audit.verify(self.root, self.panel)

    def test_receipt_changed_after_fit(self):
        fit = audit._fit

        def changing_fit(rows):
            self.lock.write_bytes(self.lock.read_bytes()+b" ")
            return fit(rows)

        with patch.object(audit, "_fit", side_effect=changing_fit), self.assertRaisesRegex(
                ValueError, "Freeze changed"):
            audit.verify(self.root, self.panel)
