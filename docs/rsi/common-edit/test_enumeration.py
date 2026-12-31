"""Fabricated search pages and transport failures with no live requests."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import enumeration as e
import literature_http as h


def response():
    term = ('("Proteomics"[MeSH Terms:noexp] OR "Protein Domains"[MeSH Terms:noexp]) '
            'AND "english"[Language] AND "hasabstract"[All Fields] '
            'AND "journal article"[Publication Type:noexp] AND 2021[Date - Publication]')
    return dict(count="3", retstart="0", retmax="3", idlist=["100", "19", "999"], querytranslation=term)


def data(**fields):
    return h.pack(dict(header={}, esearchresult=dict(response(), **fields)))


class Records(unittest.TestCase):
    def test_search(self):
        self.assertEqual(e.parse_page(data(), 2021)[0], ["100", "19", "999"])
        original = response()["querytranslation"]
        for item in [data(count="10000"), data(retmax="2"), data(retstart="1"), data(idlist=["12", "12", "13"]),
                     data(querytranslation=original.replace(":noexp", "")),
                     data(querytranslation=original.replace("(", "").replace(")", "")),
                     data(querytranslation=original.replace("2021", "2016")), data(warninglist={"x": 1})]:
            with self.subTest():
                with self.assertRaises(ValueError):
                    e.parse_page(item, 2021)
        self.assertEqual(len({e.link(y) for y in e.YEARS}), 10)
        for name in e.SPEC:
            h.read(e.HERE / name, e.SPEC[name])

    def test_sample(self):
        p = {y: (["1", *[str(y * 1000 + x) for x in range(830)]], "q") for y in e.YEARS}
        a, b = e.select(p)
        self.assertEqual(len(a), 8000)
        self.assertEqual(b["cross_year"], 1)
        self.assertFalse(any(x == "1" for _, x in a))
        for numbers, _ in p.values():
            numbers.reverse()
        self.assertEqual(e.select(p)[0], a)
        p[2025][0].append("1")
        with self.assertRaises(ValueError):
            e.select(p)

    def test_addresses(self):
        with self.assertRaises(ValueError):
            h.address("efetch", {"db": "pubmed", "id": "1,1", "retmode": "xml"})
        self.assertTrue(h.address("efetch", {"db": "pubmed", "id": "1,2", "retmode": "xml"}).startswith(h.SITE))
        with self.assertRaises(ValueError):
            h.address("other", {"db": "pubmed"})

    @patch("literature_http.time.sleep")
    def test_durable(self, wait):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            key, url = "ids-2021", e.link(2021)
            sender = lambda _: ("ok", 200, data())
            first = h.receive(root, key, url, True, sender)
            h.consistent(root, first[1])
            self.assertEqual(first, h.receive(root, key, url, False))
            self.assertEqual(first, h.receive(root, key, url, True, lambda _: self.fail("duplicate")))
            self.assertEqual(wait.call_count, 1)
            with self.assertRaises(ValueError):
                h.receive(root, key, e.link(2019), True, sender)
            next(root.glob("*.bin")).write_bytes(b"changed")
            with self.assertRaises(ValueError):
                h.receive(root, key, url, True, sender)

    @patch("literature_http.time.sleep")
    def test_stop(self, wait):
        for result in ("denied", "refused", "redirect", "too_large"):
            with tempfile.TemporaryDirectory() as d:
                root = Path(d).resolve()
                for _ in range(2):
                    with self.assertRaises(ValueError):
                        h.receive(root, "ids-2021", e.link(2021), True, lambda _: (result, 429, b"closed"))
                self.assertEqual(len(list(root.glob("*.start"))), 1)
        with tempfile.TemporaryDirectory() as d:
            source = iter([("temporary", 503, b"service"), ("ok", 200, data())])
            args = Path(d).resolve(), "ids-2021", e.link(2021)
            with patch("literature_http.utc", side_effect=[
                    "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:01+00:00",
                    "2026-01-01T00:00:05+00:00", "2026-01-01T00:00:06+00:00"]):
                final, rows = h.receive(*args, True, lambda _: next(source))
            self.assertEqual(final, data())
            self.assertEqual(len(rows), 2)
            h.consistent(args[0], rows)
            rows[1][0]["utc"] = rows[0][0]["utc"]
            with self.assertRaises(ValueError):
                h.consistent(args[0], rows)


if __name__ == "__main__":
    unittest.main()
