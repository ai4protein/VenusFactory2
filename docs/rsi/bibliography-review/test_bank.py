"""Synthetic bank checks. All file operations use a temporary fixture."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

import numpy as np

import bank


def table(n):
    return bank.f.Table(tuple(range(1, n+1)), np.zeros((n, 12), dtype=np.int64))


class Metrics(TestCase):
    def test_counts_charge_every_slot(self):
        six = table(6)
        six.raw[:, 0] = np.arange(6)
        data = [([], table(0)), ([1], table(0)), ([1], table(4)),
                ([1], table(5)), ([1], six)]
        # Only column zero replaces one item. Only the other columns tie at five.
        self.assertEqual(bank.counts(iter(data)), dict(
            questions=5, slots=25, available=14, missing=11, rows=15,
            empty=2, under_five=3, seedless=1, displaced=[1]*11+[0]*55,
            cutoff_ties=[0]+[1]*11, mean_ceiling=100*11/(66*25), max_ceiling=4))
        empty = bank.counts([])
        self.assertEqual(empty["slots"], 0)
        self.assertIsNone(empty["mean_ceiling"])
        self.assertIsNone(empty["max_ceiling"])

    def test_binary_format_and_corruption(self):
        one = table(1)
        one.raw[0] = np.arange(12)
        blob = pack("<13q", 1, *range(12))
        self.assertEqual(bank.encode(one), blob)
        self.assertEqual(bank.decode(b"", bank.digest(b"")).raw.shape, (0, 12))
        with self.assertRaises(ValueError):
            bank.decode(blob, bank.digest(b""))
        for invalid in (blob[:-1], blob+blob, bytes(len(blob)), pack("<q", -1)+blob[8:]):
            with self.subTest(size=len(invalid)), self.assertRaises(ValueError):
                bank.decode(invalid, bank.digest(invalid))
        for raw in (one.raw[:, :-1], one.raw.astype(np.int16), one.raw[:0]):
            with self.assertRaises(ValueError):
                bank.encode(bank.f.Table(one.items, raw))
        for key in (True, "1", 0, -1):
            with self.assertRaises(ValueError):
                bank.path(key)


class Rebuild(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        store = root/"numeric"
        plan = b"synthetic plan"
        (root/"RANKING.md").write_bytes(plan)
        self.enterContext(mock.patch.multiple(
            bank, ROOT=root, STORE=store, MANIFEST=store/"manifest.json",
            PLAN=bank.digest(plan), PUBLIC=root/"blind.json"))
        self.enterContext(mock.patch.object(bank.a, "PUBLIC", root/"assignment.json"))
        bank.a.PUBLIC.write_bytes(b"synthetic assignment")
        self.enterContext(redirect_stdout(StringIO()))
        self.years = (2012, 2014, 2016, 2018, 2020)
        self.graph, self.shown, sources, panels = {}, {}, {}, {}
        for y in self.years:
            sources[str(y-1)] = [y-1]
            self.graph[y-1] = (y-1, dict(number=y-1, year=y-1, status="covered",
                                         links=[1, 2, 3, 3000+y]))
            panels[str(y)] = [[y]]
            self.shown[y] = dict(number=y, year=y, status="covered", seeds=[1])
        # These keys are deliberately absent. Even looking up a future row fails.
        sources.update({"2020": [9000], "2021": [9001]})
        panels.update(fit=[[41, 42]], diagnostic=[[43]])
        self.shown[41] = dict(self.shown[2012], number=41, seeds=[])
        self.shown[42] = dict(self.shown[2012], number=42, seeds=[99])
        self.shown[43] = dict(self.shown[2020], number=43)
        self.view = dict(sources=sources, panels=panels)
        self.mask = {2}, {sha256(b"3").hexdigest()}

    def build(self, create=False):
        return bank.produce(self.view, self.graph, self.shown, self.mask, create)

    def test_all_panels_and_read_only_replay(self):
        result = self.build(True)
        self.assertEqual(json.loads(bank.PUBLIC.read_bytes()), result)
        manifest = json.loads(bank.MANIFEST.read_bytes())
        self.assertEqual(set(manifest), set(map(str, self.shown)))
        self.assertEqual(result["manifest"], sha256(bank.MANIFEST.read_bytes()).hexdigest())
        panels = result["panels"]
        self.assertEqual(set(panels), set(self.view["panels"]))
        self.assertEqual(panels["fit"]["seedless"], 1)
        self.assertEqual(panels["fit"]["missing"], 10)
        self.assertEqual(panels["diagnostic"], panels["2020"])
        for key, rec in self.shown.items():
            data = bank.read_table(key, manifest)
            if key in (41, 42):
                self.assertEqual(data.items, ())
                continue
            y = rec["year"]
            n = 1+self.years.index(y)
            panel = panels[str(y)]
            self.assertEqual((panel["sources"], panel["rows"], panel["missing"]), (n, n, 5-n))
            expected = sorted((3000+t for t in self.years if t <= y),
                              key=lambda i: sha256(f"review-tie-v1/{key}/{i}".encode()).digest())
            self.assertEqual(list(data.items), expected)
            for item, row in zip(data.items, data.raw, strict=True):
                lag = y-(item-3000-1)
                self.assertEqual(row.tolist(), [1, 1, 1, 1, 1, 707106, 500000, 500000,
                                                1000000//lag, 707106, 1000000, 1000000//n])
        original = Path.open

        def readonly(path, mode="r", *args, **kwargs):
            self.assertIn(mode, ("r", "rb"))
            return original(path, mode, *args, **kwargs)

        with mock.patch.object(Path, "open", readonly), mock.patch.object(
                bank, "protect", side_effect=AssertionError("unexpected write")):
            self.assertEqual(self.build(), result)

    def test_membership(self):
        self.build(True)
        for change in (dict(year=2014), dict(number=41), dict(status="absent")):
            with mock.patch.dict(self.shown[2012], change), self.assertRaises(ValueError):
                self.build()
        with mock.patch.dict(self.view["panels"], {"2012": [[2012], [41]]}):
            with self.assertRaises(ValueError):
                self.build()
        with mock.patch.dict(self.graph[2011][1], year=2013), self.assertRaises(ValueError):
            self.build()

    def test_swapped_manifest(self):
        self.build(True)
        index = json.loads(bank.MANIFEST.read_bytes())
        index["2012"], index["2014"] = index["2014"], index["2012"]
        bank.MANIFEST.write_bytes(bank.wire(index))
        with self.assertRaises(ValueError):
            bank.read_table(2012, index)
        with self.assertRaises(ValueError):
            self.build()

    def test_reject_resealed_table_and_missing_file(self):
        self.build(True)
        index = json.loads(bank.MANIFEST.read_bytes())
        altered = bank.path(2012).read_bytes()[:-1]+b"\x01"
        bank.path(2012).write_bytes(altered)
        index["2012"] = bank.digest(altered)
        bank.MANIFEST.write_bytes(bank.wire(index))
        with self.assertRaises(ValueError):
            self.build()
        bank.path(2012).unlink()
        with self.assertRaises(ValueError):
            bank.read_table(2012, index)
        with self.assertRaises(ValueError):
            self.build()
        self.assertFalse(bank.path(2012).exists())

    def test_unexpected_file_or_drift(self):
        self.build(True)
        extra = bank.STORE/"extra.bin"
        extra.write_bytes(b"")
        with self.assertRaises(ValueError):
            self.build()
        extra.unlink()
        for path in (bank.a.PUBLIC, bank.PUBLIC, bank.ROOT/"RANKING.md"):
            old = path.read_bytes()
            path.write_bytes(old+b" ")
            with self.subTest(name=path.name), self.assertRaises(ValueError):
                self.build()
            path.write_bytes(old)
