"""Check a second implementation against edge cases and a full generated allocation."""
from random import Random
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as tree

from test_projection import frame, item
import projection
import read_positions as r


class Reader(unittest.TestCase):
    def test_unicode(self):
        example = ["a1.2.3 XX" + chr(0x2082) + "elE", "A_B 23 4 -- " + chr(0x212a) + " k",
                   "q" * 21, "".join(chr(x) for x in range(4000))]
        words = projection.old.pairing.occurrences(example)
        values = r.wordlist(example)
        self.assertEqual([z[-1] for z in words], values)
        loc = list(range(len(values)))
        self.assertEqual(projection.old.word_shape.project(words, loc), r.features(values, loc))

    def test_markup(self):
        row, article = item()
        node = article.find(".//AbstractText")
        extra = tree.SubElement(node, "i")
        extra.text = "addition"
        extra.tail = " word2"
        citation = article.find("MedlineCitation")
        words = projection.old.pairing.occurrences(projection.m.abstract(citation.find("Article")))
        self.assertEqual([z[-1] for z in words], r.cleaned(citation))
        self.assertEqual(len(words), 81)

    def test_random(self):
        rng = Random(932)
        for _ in range(10):
            body = ["".join(rng.choices("azBY0!/_123jVFKL6789 ", k=800)) for _ in range(5)]
            words = projection.old.pairing.occurrences(body)
            active = r.wordlist(body)
            expected = projection.m.pick("101", words)
            self.assertEqual(expected, r.recover("101", active))
            self.assertEqual(projection.old.word_shape.project(words, expected), r.features(active, expected))
        with self.assertRaises(ValueError):
            r.recover("1", ["A", "a"] * 80)

    def test_reconstruction(self):
        data, entries = frame()
        with patch.object(r, "marks", side_effect=AssertionError):
            self.assertEqual(r.readback(data["roster"], reversed(entries)), projection.build(data, entries))
        for part in projection.PARTS:
            with patch.object(r, "features", side_effect=AssertionError):
                self.assertEqual(r.readback(data["roster"], entries, part), projection.build(data, entries, part))
        with self.assertRaises(ValueError):
            r.readback(data["roster"], entries[1:], "teaching")
        with self.assertRaises(ValueError):
            r.readback(data["roster"], entries, "title")


if __name__ == "__main__":
    unittest.main()
