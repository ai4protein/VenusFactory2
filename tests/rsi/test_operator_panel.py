"""Only synthetic titles and labels. All authorization checks use temporary files."""
from hashlib import sha256
import json
from math import log
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from scripts.evidence_lab import operator_panel as op


A, B = op.TOPICS[:2]


def row(pid, tags):
    return f"0\t{pid}\t0\t0\t0\t{tags}\n".encode()


class TopicTests(TestCase):
    def test_categories_are_unioned_once_per_pmid(self):
        rows = [row(1, A.upper()+"||Unclassified"), row(1, B+"||"+A),
                row(2, "unclassified"), row(3, A)]
        expected = ({"1": {A, B}, "2": set(), "3": {A}}, 4)
        self.assertEqual(op._subjects(rows), expected)
        self.assertEqual(op._subjects(reversed(rows)), expected)

    def test_invalid_label_archive_rows(self):
        for item in (row("01", A), row("0", B), row(5, "missing"), row(1, A+"||"), b"bad"):
            with self.subTest(item=item), self.assertRaises(ValueError):
                op._subjects([item])
        with TemporaryDirectory() as tmp:
            parent = Path(tmp)/"upclass-feasibility-validation"
            parent.mkdir()
            (parent/op.ARCHIVE).write_bytes(b"not a labels archive")
            with self.assertRaisesRegex(ValueError, "Changed labels"):
                op._labels(Path(tmp))

    def test_hand_calculated_statistics(self):
        examples = [("alpha xy", {A})]*2 + [("beta yr", {B})]*2
        model = op._fit(examples)
        self.assertEqual(op._fit(reversed(examples)), model)
        self.assertEqual((model.n, model.tokens), (4, 8))
        direct = op._scores(model, "alpha xy")
        idf, lift, other = [round(1_000_000*log(x)) for x in (5/3, 4/3, 2/3)]
        self.assertEqual(direct[0], [2, 2*idf, 2*lift, lift, 8*idf**2, 2*lift, lift, lift])
        self.assertEqual(direct[1], [0, 0, 2*other, other, 0, 0, other, other])
        self.assertTrue(all(v == [0]*8 for v in direct[2:]))
        self.assertEqual(op._scores(model, "zzz"), [[0]*8 for _ in op.TOPICS])
        repeated = op._scores(model, "alpha alpha xy unseen")[0]
        self.assertEqual(repeated[:4], [2, 2*idf, 2*lift, 3*lift//4])
        self.assertEqual(repeated[5], sum(22*f*8*lift//((10*f+3)*8+9*4*4) for f in (1, 2)))

    def test_fusion_and_ties(self):
        # Half the base methods prefer ascending indexes, the others descending.
        fake = lambda _, s: [[int(s), -int(s)]*4 for _ in op.TOPICS]
        descending, ascending = list(range(99, 89, -1)), list(range(10))
        with patch.object(op, "_scores", side_effect=fake):
            ranks = op._top_ten(None, list(map(str, range(100))))
        self.assertEqual(len(ranks), 10)
        for by_method in ranks:
            self.assertEqual(by_method[:8], [descending, ascending]*4)
            for j, fusion in enumerate(op.FUSIONS):
                expected = sorted(range(100), key=lambda i: -sum(
                    10**9//(60+(i+1 if k%2 else 100-i)) for k in fusion))[:10]
                self.assertEqual(by_method[8+j], expected)
        self.assertEqual(ranks[0][8][:2], [0, 99])

    def test_held_labels_only_used_after_complete_pool_ranking(self):
        data = {str(i): f"fixture {i}" for i in range(301)}
        unlocked = {"0"}
        calls = []

        class Guarded(dict):
            def __getitem__(self, k):
                if k not in unlocked:
                    raise AssertionError("Label read before full ranking")
                return super().__getitem__(k)

        def rank(model, pool):
            self.assertEqual(model.n, 1)
            self.assertNotIn("1", model.words)
            calls.append(pool)
            unlocked.update(s.split()[-1] for s in pool)
            return [[list(range(10)) for _ in range(16)] for _ in range(10)]

        labels = Guarded({p: {A} for p in data})
        with patch.object(op, "_top_ten", side_effect=rank):
            result = op._panel(["0"], list(data)[1:], data, labels)
        self.assertEqual([len(pool) for pool in calls], [100, 100, 100])
        self.assertEqual(result[0]["reviews"][0], [[10000]*16]*3)


class InventoryTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.titles = {str(i): f"fixture {i}" for i in range(1, 613)}
        self.labels = {p: {A} for p in self.titles}
        self.titles["611"] = self.titles["612"]
        self.labels["611"] = set()  # Ineligible alias still removes its partner.
        self.labels["610"] = set()
        for context in (patch.object(op, "ROOT", self.root),
                        patch.object(op, "TRAIN", 8),
                        patch.object(op, "_labels", return_value=self.labels),
                        patch.object(op, "_titles", return_value=(self.titles, {"retained": 612}))):
            context.start()
            self.addCleanup(context.stop)
        self.lock = self.root/op.STUDY/"frozen.json"

    def freeze(self):
        files = {}
        for key in op.REQUIRED:
            target = self.root/key
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.name == "inventory.json":
                target.write_text(json.dumps(op.build(self.root)), encoding="utf8")
            else:
                target.write_bytes(b"synthetic")
            files[key] = sha256(target.read_bytes()).hexdigest()
        self.lock.write_text(json.dumps(files), encoding="utf8")
        return files

    def test_closed_inventory_is_deterministic_and_unscored(self):
        with patch.object(op, "_fit", side_effect=AssertionError), patch.object(
                op, "_top_ten", side_effect=AssertionError):
            meta = op.build(self.root)
            self.assertEqual(meta, op.build(self.root, False))
            for bad in ("True", None, 1, 0):
                with self.assertRaises(TypeError):
                    op.build(self.root, bad)
        self.assertEqual([meta[k] for k in ("residual_aliases","no_specific_topic","eligible",
                                            "training","evaluated","groups","remainder")],
                         [2, 1, 609, 8, 600, 2, 1])
        expected = sorted(map(str, range(1, 610)), key=lambda x:
                          sha256(("vf-operator-split-v1|"+x).encode("ascii")).digest())
        _,train,held,_,_ = op._prepare(self.root)
        self.assertEqual(train, expected[:8])
        self.assertEqual(held, expected[8:608])
        self.assertFalse(set(train) & set(held))
        with patch.object(op, "_titles", return_value=(dict(reversed(self.titles.items())), meta["source"])):
            self.assertEqual(meta, op.build(self.root))

    def test_normalization_linkage_and_coverage(self):
        self.titles["1"] = "not NORMALIZED"
        with self.assertRaisesRegex(ValueError, "normalized"):
            op.build(self.root)
        self.titles["1"] = "fixture 1"
        self.labels.pop("1")
        with self.assertRaisesRegex(ValueError, "Unlinked"):
            op.build(self.root)
        self.labels["1"] = {A}
        with patch.object(op, "TRAIN", 310), self.assertRaisesRegex(ValueError, "Insufficient"):
            op.build(self.root)

    def test_synthetic_scoring_and_evaluation_label_permutation(self):
        _,train,held,_,_ = op._prepare(self.root)
        seen = []
        real = op._top_ten

        def record(model, pool):
            heads = real(model, pool)
            seen.append((pool, heads))
            return heads

        with patch.object(op, "_top_ten", side_effect=record):
            self.freeze()
            output = op.build(self.root, score=True)
            self.labels[held[0]] = {B}
            self.freeze()
            changed = op.build(self.root, score=True)
        self.assertEqual(seen[:6], seen[6:])
        self.assertEqual([t for pool,_ in seen[:6] for t in pool], [self.titles[p] for p in held])
        self.assertEqual([r["topic"] for r in output["rows"]], [1, 2])
        self.assertEqual(output["rows"][0]["reviews"], [[[10000]*16]*3]+[[[0]*16]*3]*9)
        self.assertEqual(changed["rows"][0]["reviews"][0][0], [9000]*16)
        self.assertEqual(changed["rows"][0]["reviews"][1][0], [1000]*16)
        self.assertEqual(output["rows"][1], changed["rows"][1])

    def test_freeze_must_verify_every_file_before_scoring(self):
        with patch.object(op, "_panel", side_effect=AssertionError):
            with self.assertRaises(ValueError):
                op.build(self.root, True)
            files = self.freeze()
            for name in op.REQUIRED:
                path = self.root/name
                original = path.read_bytes()
                path.write_bytes(b"changed")
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, "Frozen bytes"):
                    op.build(self.root, True)
                path.write_bytes(original)
            extra = self.root/"additional"
            extra.write_bytes(b"changed")
            for name in ("additional", "../escape", "/absolute", r"..\escape", "C:/outside",
                         "nested/./file", "nested//file"):
                self.lock.write_text(json.dumps({**files, name: "0"*64}), encoding="utf8")
                with self.subTest(name=name), self.assertRaises(ValueError):
                    op.build(self.root, True)
            self.lock.write_text('{"x":1,"x":2}', encoding="utf8")
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                op.build(self.root, True)
            self.lock.write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "Incomplete"):
                op.build(self.root, True)

    def test_changed_metadata_and_content_remain_closed(self):
        self.freeze()
        self.labels["1"] = {B}
        with patch.object(op, "_panel", side_effect=AssertionError), self.assertRaisesRegex(
                ValueError, "inventory mismatch"):
            op.build(self.root, score=True)
        self.labels["1"] = {A}
        self.titles["2"] = "changed title"
        with patch.object(op, "_panel", side_effect=AssertionError), self.assertRaisesRegex(
                ValueError, "inventory mismatch"):
            op.build(self.root, score=True)
