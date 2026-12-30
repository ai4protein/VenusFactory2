"""Synthetic catalogue only. Tests never call an external data source."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree as ET

import heading_sample as run
import heading_projection as p
import baseline_parts as b
from transport import pack, digest, write, append

SAMPLE = """<PubmedArticle><MedlineCitation Status="MEDLINE" IndexingMethod="Manual">
<PMID>101</PMID><Article>
<Journal><ISSN>1234-5679</ISSN><JournalIssue><PubDate><Year>2002</Year></PubDate></JournalIssue>
<Title>Example Journal</Title></Journal>
<Language>eng</Language><ArticleTitle>Printed <i>Journals</i> Across Many Shelves</ArticleTitle>
<Abstract><AbstractText>Red and green</AbstractText></Abstract>
<AuthorList><Author><LastName>Example</LastName><ForeName>Alice</ForeName><Initials>AB</Initials>
</Author></AuthorList></Article>
<MedlineJournalInfo><NlmUniqueID>1234</NlmUniqueID></MedlineJournalInfo>
<MeshHeadingList>
<MeshHeading><DescriptorName UI="D123" MajorTopicYN="N">New Shelf Signs</DescriptorName>
<QualifierName MajorTopicYN="Y">extra</QualifierName></MeshHeading>
<MeshHeading><DescriptorName UI="D321" MajorTopicYN="N">Bookmarks Red Green Blue</DescriptorName></MeshHeading>
</MeshHeadingList></MedlineCitation>
<PubmedData><ArticleIdList><ArticleId IdType="doi">DOI: 10.0/XYZ</ArticleId>
<ArticleId IdType="pmc">PMC111</ArticleId></ArticleIdList></PubmedData></PubmedArticle>"""


def record(raw=SAMPLE, branch=("D123",)):
    return p.project(ET.fromstring(raw), branch)


class FieldTests(unittest.TestCase):
    def test_annotation_and_fields(self):
        row, reason = record()
        self.assertEqual(reason, "projected")
        self.assertEqual(row[1], ["PMC111"])
        self.assertEqual(row[2], p.key("printed journals across many shelves"))
        self.assertEqual(row[4][0][0], p.key("10.0/xyz"))
        self.assertEqual(len(row[-1][1]), 2)
        self.assertIn("shelf", row[-1][3][0])
        self.assertNotIn("extra", row[-1][3][0])
        self.assertIn("bookmarks", row[-1][3][1])
        payload = pack(row)
        for s in (b"Example Journal", b"Red and green", b"AB", b"Alice", b"10.0/xyz"):
            self.assertNotIn(s, payload)

    def test_no_title_in_query(self):
        other = record(SAMPLE.replace("Printed", "Jumbo"))[0]
        self.assertEqual(other[-1][3], record()[0][-1][3])
        self.assertNotEqual(other[2], record()[0][2])

    def test_title_abstract_keyword_exclusion(self):
        for xml in (
            SAMPLE.replace("Printed", "Proteins"),
            SAMPLE.replace("Red and green", "PROTEIN content"),
            SAMPLE.replace(
                "</MedlineCitation>",
                "<KeywordList><Keyword>protein-chain</Keyword></KeywordList></MedlineCitation>",
            ),
            SAMPLE.replace(
                "</MedlineCitation>",
                "<OtherAbstract><AbstractText>proteins</AbstractText></OtherAbstract></MedlineCitation>",
            ),
        ):
            self.assertEqual(record(xml)[1], "literal")

    def test_missing_index_fields(self):
        for a, b_, failure in [
            ("Manual", "unspecified", "indexing"),
            ("eng", "spa", "language"),
            ("2002", "2007", "period"),
            ("2002", "1979", "period"),
            ("1234-5679", "1234-5670", "journal"),
            ('MajorTopicYN="N"', "", "descriptors"),
            ("<Author>", '<Author ValidYN="N">', "authors"),
        ]:
            self.assertEqual(record(SAMPLE.replace(a, b_))[1], failure)
        self.assertEqual(record(branch=())[1], "scope")

    def test_early_late_boundaries(self):
        for y in ("1980", "1999", "2000", "2006"):
            row, reason = record(SAMPLE.replace("2002", y))
            self.assertEqual(reason, "projected")
            self.assertEqual(row[-1][0], int(y))

    def test_short_and_repeated_words(self):
        xml = SAMPLE.replace("Bookmarks Red Green Blue", "Protein proteins")
        self.assertEqual(record(xml)[1], "descriptors")
        self.assertEqual(
            record(SAMPLE.replace("New Shelf Signs", "Protein New Shelf Signs"))[0][-1][3],
            record()[0][-1][3],
        )

    def test_rejections_count_in_private_inventory(self):
        stats, rows = p.extract(
            [ET.fromstring(x) for x in [SAMPLE, SAMPLE.replace("eng", "spa")]], {"D123"}
        )
        self.assertEqual(stats["records"], 2)
        self.assertEqual(rows[0][:6], rows[1][:6])
        self.assertIsNone(rows[1][-1])
        self.assertEqual(p.projection_check(rows, stats), digest(pack(rows)))
        rows[0][-1][3][0].append("protein")
        with self.assertRaises(ValueError):
            p.projection_check(rows, stats)

    def test_empty_dates_and_invalid_ids(self):
        self.assertEqual(record(SAMPLE.replace("2002", "2001-02"))[1], "period")
        with self.assertRaises(ValueError):
            record(SAMPLE.replace("<PMID>101", "<PMID>10X"))


class BoundaryTests(unittest.TestCase):
    def setUp(self):
        t = TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.private = self.root / "sample"
        self.private.mkdir()
        self.log = self.root / "log"
        self.part = run.GRID[0]
        self.seq = run.GRID[:2]

    def test_exclusions(self):
        self.assertEqual(len(set(run.GRID)), 84)
        self.assertTrue(set(b.PILOT).isdisjoint(run.GRID))
        self.assertEqual((min(run.GRID), max(run.GRID)), (224, 556))

    def test_incomplete_transaction_cannot_resume(self):
        self.assertEqual(run.layout(self.log, self.private, False, True, self.seq), [])
        append(self.log, dict(event="start", item=b.name(self.part) + ".md5", attempt=1))
        with self.assertRaises(ValueError):
            run.layout(self.log, self.private, False, True, self.seq)

    def test_dangling_part(self):
        write(b.path(self.private, self.part), [1])
        with self.assertRaises(ValueError):
            run.layout(self.log, self.private, False, True, self.seq)

    def test_missing_or_edited_projection(self):
        for k, suffix in enumerate((".md5", "")):
            stamp = f"2000-01-01T00:00:0{2 * k}.000+00:00"
            v = dict(item=b.name(self.part) + suffix, attempt=1, utc=stamp)
            append(self.log, dict(event="start", **v))
            append(self.log, dict(event="received", size=1, sha256="0" * 64, **v))
        append(
            self.log,
            dict(
                event="recorded",
                utc=stamp,
                part=self.part,
                source="0" * 64,
                companion="0" * 64,
                checksum="1" * 32,
                projection=digest(pack([0])),
            ),
        )
        with self.assertRaises(ValueError):
            run.layout(self.log, self.private, False, True, self.seq)
        write(b.path(self.private, self.part), [0])
        self.assertEqual(len(run.layout(self.log, self.private, False, True, self.seq)), 1)
        with self.assertRaises(ValueError):
            run.layout(self.log, self.private, True, True, self.seq)
        b.path(self.private, self.part).write_bytes(pack([1]))
        with self.assertRaises(ValueError):
            b.inspect(self.log, [self.part], self.private)
