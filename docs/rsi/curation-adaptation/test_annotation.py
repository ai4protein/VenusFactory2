import unittest
from unittest.mock import patch
import xml.etree.ElementTree as xml

import annotation as a
import pairing as p


class Alignment(unittest.TestCase):
    def test_nested_xml_preserves_all_tails(self):
        node = xml.fromstring(
            '<sentence>One <cons sem="G#other">two <cons sem="G#protein_family_or_group">three'
            ' <cons sem="G#other">four</cons> five</cons> six</cons> seven.</sentence>')
        text, spans = a.xml_sentence(node)
        self.assertEqual(text, "One two three four five six seven.")
        self.assertEqual(spans, [(8, 23)])
        self.assertEqual(a.labels([(text, spans)], p.occurrences([text]), range(7)), [0, 0, 1, 1, 1, 0, 0])

    def test_nested_positive_overlap(self):
        text, ranges = a.xml_sentence(xml.fromstring(
            '<sentence><cons sem="G#protein_complex"><cons sem="G#protein_molecule">red</cons> '
            'box</cons> blue</sentence>'))
        self.assertEqual(ranges, [(0, 3), (0, 7)])
        self.assertEqual(a.labels([(text, ranges)], p.occurrences([text]), (2, 0, 1)), [0, 1, 1])

    def test_composite_semantics(self):
        cases = [
            ("(AND G#protein_molecule G#other)", True), ("(OR G#other G#protein)", True),
            ("G#protein_domain_or_region", True), ("G#proteinase", False), ("XG#protein", False),
            ("G#not_protein", False), ("G#other", False),
        ]
        for value, hit in cases:
            with self.subTest(value=value):
                node = xml.fromstring(f'<sentence><cons sem="{value}">box</cons></sentence>')
                self.assertEqual(bool(a.xml_sentence(node)[1]), hit)

    def test_empty_and_wrong_xml(self):
        for example in ('<sentence><cons sem="G#protein"/></sentence>', '<title>title</title>'):
            with self.assertRaises(ValueError):
                a.xml_sentence(xml.fromstring(example))

    def test_body_coordinates_and_unicode(self):
        rows = [("T1", "GENE-N", "0", "2", "标题"), ("T2", "GENE-Y", "3", "7", "αbox"),
                ("T3", "GENE", "9", "10", "Ω"), ("T4", "OTHER", "0", "0", "")]
        self.assertEqual(a.gene_intervals("标题", "αbox, Ω", rows), [(0, 4), (6, 7)])
        self.assertEqual(a.gene_intervals("x", "abc", []), [])

    def test_bad_offsets_fail(self):
        for start, end, exact in [("0", "3", "x y"), ("1", "3", " y"), ("2", "3", "z"),
                                  ("2", "2", ""), ("2", "4", "y"), ("-1", "2", "x")]:
            with self.subTest(start=start, end=end):
                with self.assertRaises(ValueError):
                    a.gene_intervals("x", "y", [("T1", "GENE", start, end, exact)])
        with self.assertRaises(ValueError):
            a.gene_intervals("x", "y", [("T1", "GENE", "2", "3", "y")] * 2)

    def test_all_tags_and_first_line(self):
        for tag in a.TAGS | {"O"}:
            data = a.profields([("x", "B-protein"), ("a/b", tag)], ["x", "a/b"], ["x"])
            self.assertEqual(len(data), 1)
            self.assertEqual(a.labels(data, p.occurrences(["a/b"]), [1, 0]), [int(tag != "O")] * 2)

    def test_wrong_tags_or_tokenization_fail(self):
        for rows in [[("x", "O"), ("abc", "X")], [("x", "O"), ("ab", "O")], [("x", "O")]]:
            with self.assertRaises(ValueError):
                a.profields(rows, ["x", "abc"], ["x"])

    def test_overlap_uses_half_open_intervals(self):
        text = "ab cd, ef gh ij"
        records = [(text, [(1, 2), (5, 7), (8, 10)])]
        words = p.occurrences([text])
        self.assertEqual(a.labels(records, words, [0, 1, 2, 3, 4]), [1, 0, 1, 0, 0])
        self.assertEqual(a.labels([(text, [])], words, [0, 3]), [0, 0])

    def test_coordinate_and_text_consistency(self):
        for records in [[("x", [(0, 2)])], [("xy", [])], [("z", [(0, 1)])]]:
            with self.assertRaises(ValueError):
                a.labels(records, p.occurrences(["a"]), [0])

    def test_unlisted_corpus_rejected(self):
        with self.assertRaises(ValueError):
            list(a.annotated([dict(group="unknown", index=1)]))

    def test_unselected_collections_never_open_archives(self):
        with patch.object(a.a, "genia", side_effect=AssertionError), \
                patch.object(a.a, "corpus", side_effect=AssertionError), \
                patch.object(a.d, "official", side_effect=AssertionError):
            self.assertEqual(list(a.annotated([])), [])

    def test_no_evaluation_release_switch(self):
        for flag in ("--record-observations", "--record-endpoints", "--record", "--check-teaching"):
            with self.assertRaises(ValueError):
                a.run([flag])


if __name__ == "__main__":
    unittest.main()
