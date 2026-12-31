from unittest import TestCase
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from pathlib import Path

from archive_client import pack
import fetch_metadata as m


def mock_page(ids, observed, source="MED", **fields):
    req = dict(queryString=m.query(ids), resultType="core", cursorMark="*", pageSize=len(ids), synonym=False)
    rows = [dict(id=x, source=source, pmid=x) for x in observed]
    doc = dict(request=req, resultList=dict(result=rows), hitCount=len(observed))
    doc.update(fields)
    return doc


class Acquisition(TestCase):
    def test_size_and_order(self):
        sample = [(str(i), "2023-01-01") for i in range(10000001, 10028801)]
        chunks = list(m.prepare(sample))
        self.assertEqual(len(chunks), 400)
        self.assertEqual([row for _, batch, _ in chunks for row in batch], sample)
        self.assertEqual(len({name for name, _, _ in chunks}), 400)
        self.assertEqual([name for name, *_ in (chunks[0], chunks[-1])], ["set-000-00", "set-399-00"])
        for name, batch, uri in chunks:
            parts = parse_qs(urlsplit(uri).query)
            self.assertEqual(parts["cursorMark"], ["*"])
            self.assertEqual(parts["resultType"], ["core"])
            self.assertEqual(parts["pageSize"], ["72"])
            self.assertEqual(parts["query"], [m.query([i for i, _ in batch])])
            self.assertLess(len(uri), 2048)
        self.assertEqual(len(list(m.prepare(sample[:-71]))[-1][1]), 1)

    def test_format(self):
        self.assertEqual(m.query(["3", "4"]), "SRC:MED AND (EXT_ID:3 OR EXT_ID:4)")
        for invalid in (["1", "1"], [], ["2", "0"], ["-1"], ["a"], ["9 OR id"], ["5\n"], ["03"],
                        list(map(str, range(1, 74))), [3]):
            with self.assertRaises(ValueError):
                m.query(invalid)

    def test_threshold(self):
        self.assertTrue(m.enough(200, 199))
        self.assertFalse(m.enough(200, 198))
        self.assertFalse(m.enough(199, 198))
        self.assertTrue(m.enough(28800, 28656))
        for x, y in ((0, 0), (50, 51), (50000, 49999), (1, True)):
            with self.assertRaises(ValueError):
                m.enough(x, y)

    def test_page(self):
        expected = ["1", "2", "3"]
        doc = mock_page(expected, ["2", "1"])
        self.assertEqual([v["id"] for v in m.items(pack(doc), expected)], ["1", "2"])
        for f in [mock_page(expected, ["1", "1"]), mock_page(expected, ["4"]),
                  mock_page(expected, ["2"], source="patent"), mock_page(expected, [], error={}),
                  mock_page(expected, ["2"], hitCount=True), mock_page(expected, ["2"], hitCount=2),
                  mock_page(["1", "2"], ["1"])]:
            with self.assertRaises(ValueError):
                m.items(pack(f), expected)
        for k, invalid in (("resultType", "lite"), ("queryString", ""), ("cursorMark", "other"),
                           ("synonym", True), ("pageSize", 8)):
            bad = mock_page(expected, ["2"])
            bad["request"][k] = invalid
            with self.assertRaises(ValueError):
                m.items(pack(bad), expected)
        doc["resultList"]["result"][0]["pmid"] = "3"
        with self.assertRaises(ValueError):
            m.items(pack(doc), expected)

    @patch.object(m, "home", return_value=Path("test-data"))
    def test_no_repeat_and_no_backfill(self, unused):
        records = [(str(i), "2018-02-02") for i in range(1, 76)]
        hits = []

        def reader(folder, key, uri, online, trace):
            self.assertEqual(folder, Path("test-data/sets"))
            self.assertFalse(online)
            hits.append(key)
            part = records[0:72] if key == "set-000-00" else records[72:]
            ids = [code for code, _ in part]
            return pack(mock_page(ids, list(reversed(ids[1:]))))

        assembled = [row[:2] for _, _, result in m.batches(records, False, [], reader) for row in result]
        self.assertEqual(assembled, records[1:72] + records[73:])
        self.assertEqual(hits, ["set-000-00", "set-001-00"])
