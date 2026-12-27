"""Synthetic venue-only checks. Real pages are never used by this suite."""
from collections import Counter
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import prior_venues as p


A, B, C, D, E = (v*64 for v in "abcde")


def encode(x):
    return (json.dumps(x, sort_keys=True, separators=(",", ":"))+"\n").encode()


class Venues(unittest.TestCase):
    def test_only_the_expected_anonymous_column_is_decoded(self):
        rows = [dict(journal=A, venue=C, other=[1, 2]), dict(journal="", venue=D)]
        with patch.object(json, "loads", side_effect=AssertionError("deserialized a row")):
            self.assertEqual(p._column(encode(rows), b"journal", 2), Counter([A, ""]))
            self.assertEqual(p._column(encode(rows), b"venue", 2), Counter([C, D]))
        for raw in (encode(rows[:1]), encode([dict(journal="bad"), dict(journal=A)]),
                    encode([dict(journal=A), dict()]), encode(rows)+b"{}"):
            with self.assertRaises(ValueError):
                p._column(raw, b"journal", 2)

    def test_pinned_manifest_and_separate_pages(self):
        pages = {}
        hashes = {}
        for i, keys in enumerate(([A]*180, [A, B, ""])):
            name = f"1990-{i:04d}.json"
            data = encode([dict(journal=k) for k in keys])
            receipt = encode(dict(inputs=p._digest(data)))
            hashes[name] = p._digest(receipt)
            pages[("archive", "receipts", name)] = receipt
            pages[("archive", "inputs", name)] = data
        manifest = encode(hashes)
        pages[("archive", "1990-pages.json")] = manifest
        allowed = set(pages)

        def read(root, parts, expected):
            self.assertIn(parts, allowed)
            self.assertEqual(p._digest(pages[parts]), expected)
            return pages[parts]

        with patch.object(p, "_read", read):
            result = p._year(Path("fixture"), "archive", "1990", 183, p._digest(manifest))
            self.assertEqual(result, Counter({A: 181, B: 1, "": 1}))
            with self.assertRaisesRegex(ValueError, "census rows"):
                p._year(Path("fixture"), "archive", "1990", 180, p._digest(manifest))
            with self.assertRaisesRegex(ValueError, "census year"):
                p._year(Path("fixture"), "archive", "../0", 183, p._digest(manifest))

    def test_digest_rejection_without_real_files(self):
        with patch.object(Path, "is_file", return_value=True), \
                patch.object(Path, "is_symlink", return_value=False), \
                patch.object(Path, "is_junction", return_value=False, create=True), \
                patch.object(Path, "read_bytes", return_value=b"{}\r\n"):
            digest = p._digest(b"{}\n")
            self.assertEqual(p._read(Path("x"), ("inventory.json",), digest, public=True), b"{}\n")
            with self.assertRaisesRegex(ValueError, "digest"):
                p._read(Path("x"), ("inventory.json",), digest)
            with self.assertRaisesRegex(ValueError, "path"):
                p._read(Path("x"), ("..", "anything"), digest)

    def test_known_overlaps_are_not_summed(self):
        surveys = dict(salience={A}, editor={A, B}, reset={B}, scope={B})
        report = p.summarize([A]*11+[B]*3+[C]+[D]*10+[""], surveys, {A, C})
        self.assertEqual(report["missing"], 1)
        self.assertEqual(report["known"], dict(journals=4, records=25, ten_or_more=2))
        self.assertEqual(report["any_survey"], dict(journals=2, records=14, ten_or_more=1))
        self.assertEqual(report["outside_surveys_and_training"],
                         dict(journals=1, records=10, ten_or_more=1))
        self.assertEqual(report["intersections"]["salience+editor+training"]["records"], 11)
        self.assertEqual(report["intersections"]["editor+reset+scope"]["records"], 3)
        self.assertEqual(sum(x["records"] for x in report["intersections"].values()), 25)
        self.assertNotIn(A, json.dumps(report))
        self.assertEqual(p.summarize([], surveys)["known"]["journals"], 0)
        for bad in ([False], [None], ["not-a-digest"]):
            with self.assertRaises(ValueError):
                p.summarize(bad, surveys)

    def test_inventory_keeps_hash_sets_private(self):
        with patch.object(p, "_census", return_value=Counter([A, B, A, ""])), \
                patch.object(p, "_scope", return_value=Counter([C, D, E])):
            surveys, counts = p.inventory()
            self.assertEqual(surveys["reset"], frozenset([A, B]))
            self.assertEqual(counts["editor"]["records"], 4)
            self.assertEqual(counts["salience"]["missing"], 1)
            self.assertEqual(counts["scope"]["journals"], 3)
            self.assertEqual(counts["scope"]["digest"], p._digest(encode([C, D, E])))
            self.assertNotIn(A, json.dumps(counts))


if __name__ == "__main__":
    unittest.main()
