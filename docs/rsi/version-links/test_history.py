"""Synthetic checks for exclusion history. No acquisition or archive is needed."""
from hashlib import sha256
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import history as h


def stamp(text):
    return sha256(text.encode("ascii")).hexdigest()


class History(unittest.TestCase):
    def test_fingerprint_encodings(self):
        alias = stamp("alias")
        a, b = stamp("venue one"), stamp("venue two")
        info = h.summary(({"123", "3", "12"}, {b"z"*32, b"a"*32}, {alias}, {a}, {a, b}))
        self.assertEqual(info["roster"], stamp("3\n12\n123\n"))
        self.assertEqual(info["titles"], stamp("a"*32+"z"*32))
        self.assertEqual(info["doi_hash"], stamp('["'+alias+'"]\n'))
        self.assertEqual(info["excluded_hash"], stamp('["'+a+'"]\n'))
        self.assertEqual(info["training_hash"], stamp(json.dumps(sorted([a,b]), separators=(",",":"))+"\n"))
        self.assertEqual(info["training_banned"], 1)

    def test_wrong_key_type(self):
        for index, key in enumerate(("001", stamp("a"), b"x"*32, "X"*64, "X"*64)):
            fields = [set() for _ in range(5)]
            fields[index].add(key)
            self.assertRaises(ValueError, h.summary, tuple(fields))

    def test_catalog(self):
        prior = {"2", "3"}
        frame = dict(unique=3, excluded=1, upper_bound=2)
        ids = ["2", "9", "10"]
        self.assertEqual(h._catalog(h.encode(ids), frame, prior), set(ids))
        for invalid in (["2", "10", "9"], ["2", "9", "9"], ["4", "9", "10"], ids[:-1]):
            self.assertRaises(ValueError, h._catalog, h.encode(invalid), frame, prior)

    def test_survey_all_records_and_order(self):
        first, second = stamp("first"), stamp("second")
        rows = [dict(number="4", title=first, doi=[first, second], indexed=False),
                dict(number="1", title=second, doi=[], indexed=True),
                dict(number="3", title="", doi=[second], indexed=False)]
        blobs = {"batch-0000":h.encode(rows[:2]), "batch-0001":h.encode(rows[2:])}
        pages = {key:sha256(data).hexdigest() for key, data in blobs.items()}
        order = [x["number"] for x in rows]
        scope = dict(sample=sha256(h.encode(order)).hexdigest(),
                     records=sha256(h.encode(rows)).hexdigest())
        folder = Path(__file__).resolve().parent

        def simulate(path, expected):
            data = blobs[path.stem]
            self.assertEqual(sha256(data).hexdigest(), expected)
            return data

        with patch.object(h, "read", simulate):
            def merge(expected=scope, old=None):
                return h._aliases(folder, pages, expected, set(order), old or set(), count=3, size=2)

            self.assertEqual(merge(), ({bytes.fromhex(first), bytes.fromhex(second)}, {first, second}))
            self.assertRaises(ValueError, merge, dict(scope, sample=stamp("wrong")))
            self.assertRaises(ValueError, merge, dict(scope, records=stamp("wrong")))
            self.assertRaises(ValueError, merge, old={"4"})
            del pages["batch-0001"]
            self.assertRaises(ValueError, merge)

    def test_reader_checks_opaque_file_hash(self):
        path = Path(__file__)
        expected = sha256(path.read_bytes()).hexdigest()
        self.assertEqual(h.read(path, expected), path.read_bytes())
        self.assertRaises(ValueError, h.read, path, stamp("tampered"))
