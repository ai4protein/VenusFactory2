"""Admission, projection and access boundaries on the combined metadata inventory."""

import unittest
from unittest.mock import patch
import journal_source as source
from transport import pack, digest


class SourceTests(unittest.TestCase):
    def test_all_earlier_panel_roles_are_excluded(self):
        slots = source.selected()
        self.assertEqual(sum(i < source.SIZES[0] for i in slots), 12480)
        self.assertEqual(len(slots), 32160)
        self.assertEqual(source.selected(), slots)

    def test_a_reused_roster_digest_is_rejected(self):
        with patch.object(source, "ROSTERS", source.ROSTERS[::-1]):
            with self.assertRaises(ValueError):
                source.selected()

    def test_closed_inputs_and_available_metadata(self):
        a = source.second
        for path in [
            a.PRIVATE / "blinding" / "order.json",
            a.ROOT / "early.json",
            a.ROOT / "design_03.jsonl",
            source.b.ROOT / "design_10.jsonl",
            source.b.PRIVATE / "blinding" / "test.json",
            a.PRIVATE.parent / "linkage-scale-transfer-receipts" / "requests.jsonl",
            a.PRIVATE.parent / "linkage-scale-successor-receipts" / "private" / "item.json",
        ]:
            with self.subTest(name=path.name):
                with self.assertRaises(PermissionError):
                    source.protect("open", (path,))
        for p in [
            source.first.DIRECTORY / "file",
            a.DIRECTORY / "file",
            a.ROOT / "panels.json",
            a.ROOT / "interruption.json",
        ]:
            source.protect("open", (p,))
        source.protect("open", (3,))

    def test_unplanned_part(self):
        with self.assertRaises(ValueError):
            source.projected_path({"part": 359})

    def test_stream_checks_counts_and_hashes(self):
        data = pack(["one", "two"])
        book = [dict(projection=digest(data), summary=dict(records=2))]
        with patch.object(source, "projected_path") as fn, patch.object(source, "SIZES", (2,)):
            fn.return_value.read_bytes.return_value = data
            self.assertEqual(list(source.stream(book)), [(0, "one"), (1, "two")])
            fn.return_value.read_bytes.return_value = pack(["two", "one"])
            with self.assertRaises(ValueError):
                list(source.stream(book))
            fn.return_value.read_bytes.return_value = data
            book[0]["summary"]["records"] = 1
            with self.assertRaises(ValueError):
                list(source.stream(book))
            with self.assertRaises(ValueError):
                list(source.stream([]))
