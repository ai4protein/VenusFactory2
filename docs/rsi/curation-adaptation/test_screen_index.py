"""Synthetic editorial identities, no external records."""
import copy
import tempfile
import unittest
from pathlib import Path

import index_inputs as i
import screen_index as s


class Sources(unittest.TestCase):
    def setUp(self):
        self.docs = [dict(id="27", passages=[dict(offset=0, text="An index"), dict(offset=9)])]
        self.names = {"27": "An index"}
        self.article = (b'<article><front><article-meta>'
                        b'<article-id pub-id-type="pmid">27</article-id>'
                        b'<article-id pub-id-type="doi">10.123/example</article-id>'
                        b'<article-id pub-id-type="pmc">12</article-id>'
                        b'<title-group><article-title>An <italic>index</italic></article-title></title-group>'
                        b'</article-meta></front></article>')

    def test_pubtator(self):
        self.assertEqual(i.titles(b"27|t|An index\r\n27|a|Some text\r\n"), self.names)
        self.assertRaises(ValueError, i.titles, b"27|t|A\n27|t|A\n")

    def test_pair(self):
        self.assertEqual(list(i.paired(self.docs, self.names, 1)), [("27", "An index", (), ())])

    def test_missing_counterpart(self):
        with self.assertRaises(ValueError):
            list(i.paired(self.docs, {"27": "another title"}, 1))

    def test_extra(self):
        with self.assertRaises(ValueError):
            list(i.paired(self.docs, {"27": "An index", "26": "An index"}, 1))

    def test_precision(self):
        for v in (27, "-27", "27.0", "27 ", "0", "02", "２７"):
            self.assertRaises(ValueError, i.accession, v)

    def test_offsets(self):
        self.docs[0]["passages"][1]["offset"] = 10
        with self.assertRaises(ValueError):
            list(i.paired(self.docs, self.names, 1))

    def test_mixed_content(self):
        self.assertEqual(i.meta(self.article), ("27", "An index", ("10.123/example",), ("12",)))

    def test_xml_external(self):
        self.assertRaises(ValueError, i.meta, b'<!ENTITY example "x">' + self.article)

    def test_conflict(self):
        raw = self.article.replace(b"<title-group>", b'<article-id pub-id-type="pmid">28</article-id><title-group>')
        self.assertRaises(ValueError, i.meta, raw)

    def test_empty(self):
        self.assertRaises(ValueError, i.meta, self.article.replace(b"An <italic>index</italic>", b""))

    def test_mapped_identifier(self):
        x = self.article.replace(b'<article-id pub-id-type="pmid">27</article-id>', b"")
        self.assertRaises(ValueError, i.meta, x)
        self.assertEqual(i.meta(x, ("27", "PMC12"))[0], "27")
        self.assertRaises(ValueError, i.meta, self.article, ("28", "PMC12"))
        self.assertRaises(ValueError, i.meta, self.article, ("27", "PMC44"))

    def test_mapping(self):
        span = b"#Format\nsample-12.nxml\tPMC12\t27\n"
        self.assertEqual(i.mapping(span, b"27\n"), {"sample-12.nxml": ("27", "PMC12")})
        self.assertRaises(ValueError, i.mapping, span, b"28\n")
        self.assertEqual(i.mapping(span.replace(b"PMC12", b"PMC24"), b"27\n")["sample-12.nxml"], ("27", "PMC24"))
        self.assertRaises(ValueError, i.mapping, span.replace(b"PMC12", b"PMX24"), b"27\n")
        self.assertRaises(ValueError, i.mapping, span, b"27\n27\n")

    def test_crosswalk(self):
        x = dict(records=[dict(pmid=37, pmcid="PMC126", doi="10.123/AB")])
        self.assertEqual(i.converted(i.pack(x)), {"37": ("PMC126", "10.123/ab")})
        x["records"].append(dict(pmid=47, pmcid="PMC126", doi="10.123/Other"))
        self.assertRaises(ValueError, i.converted, i.pack(x))

    def test_exclusive(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp).resolve() / "data"
            i.store(file, b"first", True)
            self.assertRaises(FileExistsError, i.store, file, b"second", True)
            i.store(file, b"first", False)
            self.assertRaises(ValueError, i.store, file, b"second", False)
            self.assertRaises(ValueError, i.read, file, i.sha(b"incorrect"))


class History(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(number=str(n), group=g, keys=keys) for n, (g, keys) in enumerate([
            ("Train", ["A", "B"]), ("Test", ["B", "C"]), ("Dev", ["D", "E"]),
            ("Craft", ["F"]), ("Craft", ["G"])], 1)]
        self.match = {k: set() for k in s.ORDER[1:]}
        self.match["catalogue"] = {"A", "D"}
        self.match["citation_pilot"] = {"D", "F"}

    def test_flow(self):
        before = copy.deepcopy(self.rows)
        keep, table = s.screen(self.rows, self.match)
        self.assertEqual(before, self.rows)
        self.assertEqual([r["reason"] for r in keep],
                         ["duplicate", "duplicate", "catalogue", "citation_pilot", "retained"])
        self.assertEqual(table["pooled"]["hits"]["catalogue"], 2)
        self.assertEqual(table["pooled"]["multiple"], 2)
        self.assertEqual(table["Craft"]["first"]["retained"], 1)

    def test_any_order(self):
        first, counts = s.screen(self.rows, self.match)
        second, other = s.screen(list(reversed(self.rows)), self.match)
        self.assertEqual(first, list(reversed(second)))
        self.assertEqual(counts, other)

    def test_absence_of_table(self):
        del self.match["second_input"]
        self.assertRaises(ValueError, s.screen, self.rows, self.match)

    def test_bad_key(self):
        self.rows[0]["keys"].append("A")
        self.assertRaises(ValueError, s.screen, self.rows, self.match)

    def test_wrong_group(self):
        self.rows[0]["group"] = "other"
        self.assertRaises(ValueError, s.screen, self.rows, self.match)

    def test_no_eligible(self):
        self.match["citation_references"] = {"G"}
        self.assertEqual(s.screen(self.rows, self.match)[1]["pooled"]["first"]["retained"], 0)


if __name__ == "__main__":
    unittest.main()
