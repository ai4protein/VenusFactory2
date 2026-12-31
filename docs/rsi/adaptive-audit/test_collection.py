import base64
import unittest
from xml.etree import ElementTree as E

import collect_records as f
from test_calendar_counts import node


def item(n, year=2018):
    x = node(n, year=year, title="Anonymous catalogue notation for ranking citations")
    c = x.find("MedlineCitation")
    j = c.find("Article/Journal")
    E.SubElement(j, "ISSN").text = "0378-5955"
    E.SubElement(j, "Title").text = "Fictional catalogue"
    E.SubElement(E.SubElement(c, "MedlineJournalInfo"), "NlmUniqueID").text = "test-journal"
    a = E.SubElement(E.SubElement(c.find("Article"), "AuthorList"), "Author")
    E.SubElement(a, "LastName").text = "Placeholder"
    E.SubElement(a, "Initials").text = "P"
    h = c.find("MeshHeadingList/MeshHeading/DescriptorName")
    h.set("MajorTopicYN", "Y")
    h.text = "Archive Index Catalogue Pages Reference Author Titles Linking"
    return x


class CollectionTests(unittest.TestCase):
    def test_projection_round_trip(self):
        before = f.h.FIRST, f.h.LAST
        s, content = f.project([item(1), item(2, 2006), item(3, 2020)], {"D0"})
        self.assertEqual(before, (f.h.FIRST, f.h.LAST))
        rows = f.unbox(content, s)
        self.assertEqual(s["flow"], {"projected": 1, "period": 2})
        self.assertIsNone(rows[-1][-1])
        self.assertEqual(rows[0][-1][0], 2018)
        self.assertNotIn(b"placeholder", f.pack(rows).lower())
        with f.calendar():
            self.assertEqual(f.h.projection_check(rows, s), s["digest"])

    def test_all_excluded_and_restoration(self):
        s, content = f.project([item(1)], {"other"})
        self.assertEqual(s["by_year"], {})
        self.assertIsNone(f.unbox(content, s)[0][-1])
        first = f.h.FIRST
        with self.assertRaises(RuntimeError), f.calendar():
            self.assertEqual(f.h.FIRST, 2010)
            raise RuntimeError()
        self.assertEqual(first, f.h.FIRST)

    def test_size_or_digest_failure(self):
        q, data = f.project([item(4)], {"D0"})
        for n in (q["bytes"] - 1, q["bytes"] + 1, 0, f.CAP):
            with self.assertRaises(ValueError):
                f.unbox(data, dict(q, bytes=n))
        with self.assertRaises(ValueError):
            f.unbox(data, dict(q, digest="0"*64))
        with self.assertRaises(ValueError):
            f.unbox(dict(data, n=3), q)
        with self.assertRaises(ValueError):
            parts = base64.b64decode(data["rows"])
            f.unbox(dict(data, rows=base64.b64encode(parts+b"junk").decode()), q)

    def test_independent_grid(self):
        self.assertEqual(len(set(f.GRID)), 84)
        self.assertTrue(set(f.GRID).isdisjoint(f.c.PILOT))
        self.assertGreater(min(f.GRID), 557)
        with self.assertRaises(ValueError):
            f.aggregate([])


if __name__ == "__main__":
    unittest.main()
