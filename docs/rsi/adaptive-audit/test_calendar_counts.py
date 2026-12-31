from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree as E
import calendar_counts as c


def node(identity, year=2016, indexing="Manual", title="Catalogue", language="eng"):
    row = E.Element("PubmedArticle")
    ref = E.SubElement(row, "MedlineCitation", Status="MEDLINE", IndexingMethod=indexing)
    E.SubElement(ref, "PMID").text = str(identity)
    section = E.SubElement(ref, "Article")
    E.SubElement(section, "ArticleTitle").text = title
    E.SubElement(section, "Language").text = language
    issue = E.SubElement(E.SubElement(section, "Journal"), "JournalIssue")
    E.SubElement(E.SubElement(issue, "PubDate"), "Year").text = str(year)
    heading = E.SubElement(E.SubElement(ref, "MeshHeadingList"), "MeshHeading")
    E.SubElement(heading, "DescriptorName", UI="D0")
    return row


class CalendarTest(unittest.TestCase):
    def test_time_language_indexing_and_literal(self):
        q, ids = c.calendar([node(1), node(2, 2009), node(3, 2020), node(4, 2019),
                             node(5, language="deu"), node(6, indexing="Automated"),
                             node(7, title="Proteins"), node(8, 2010), node(9, "other")], {"D0"})
        self.assertEqual(q["eligible_years"], {"2016": 1, "2019": 1, "2010": 1})
        self.assertEqual(q["flow"], dict(calendar=6, indexed_english=4, scope=4, manual=8))
        self.assertEqual(len(set(ids)), 9)
        self.assertTrue(all(len(s) == 64 for s in ids))
        self.assertNotIn(b"Catalogue", c.pack([q, ids]))

    def test_no_other_topic_and_no_duplicate(self):
        self.assertEqual(c.calendar([node(10)], {"D1"})[0]["eligible_years"], {})
        with self.assertRaises(ValueError):
            c.calendar([node(10), node(10)], {"D0"})

    def test_partial_or_duplicate_record(self):
        with tempfile.TemporaryDirectory() as t:
            f = Path(t).resolve() / "log.jsonl"
            self.assertEqual(c.progress(f, c.PILOT, f.parent), [])
            f.write_bytes(c.pack(dict(event="start")))
            with self.assertRaises(ValueError):
                c.progress(f, c.PILOT, None)
            f.write_bytes(c.pack(dict(event="recorded", part=c.PILOT[1])))
            with self.assertRaises(ValueError):
                c.progress(f, c.PILOT, None)


if __name__ == "__main__":
    unittest.main()
