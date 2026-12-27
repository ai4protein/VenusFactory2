"""Use synthetic records to test a status-invariant eligibility projection."""
from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import era_metadata as m
import era_screen as s


def sample(k="1",flag="Y",heading="Type='Name'"):
    return f"""<PubmedArticle><MedlineCitation IndexingMethod="Manual">
    <PMID>{k}</PMID><DateCompleted><Year>1983</Year></DateCompleted>
    <Article><ArticleTitle>Index of <b>protein</b> papers</ArticleTitle></Article>
    <MedlineJournalInfo><NlmUniqueID>trial</NlmUniqueID></MedlineJournalInfo>
    <MeshHeadingList><MeshHeading>
    <DescriptorName UI="1" {heading} MajorTopicYN="{flag}">Term</DescriptorName>
    <QualifierName AutoHM="Y">term</QualifierName>
    </MeshHeading><MeshHeading><DescriptorName UI="2" MajorTopicYN="{flag}">Term</DescriptorName>
    <QualifierName MajorTopicYN="{flag}">term</QualifierName></MeshHeading>
    <MeshHeading><DescriptorName UI="3" AutoHM="Y">Term</DescriptorName></MeshHeading>
    </MeshHeadingList></MedlineCitation></PubmedArticle>"""


def encode(*records):
    return ("<PubmedArticleSet>"+"".join(records)+"</PubmedArticleSet>").encode()


class Metadata(unittest.TestCase):
    def test_cannot_distinguish_labels(self):
        one = m.decode(encode(sample()),["1"])
        two = m.decode(encode(sample(flag="N")),["1"])
        self.assertEqual(one,two)
        self.assertEqual(set(one[0]),m.KEYS)
        self.assertEqual(one[0]["topics"],2)
        self.assertTrue(one[0]["literal"] and one[0]["manual"] and one[0]["complete"])
        self.assertNotIn("protein",json.dumps(one))
        self.assertFalse(m.decode(encode(sample(flag="")),["1"])[0]["complete"])
        geo = m.decode(encode(sample(heading="Type='Geographic'")),["1"])[0]
        self.assertEqual(geo["topics"],1)

    def test_order(self):
        self.assertEqual([z["paper"] for z in m.decode(encode(sample(),sample("2")),
                                                        ["2","1"])],["2","1"])
        for raw in (encode(sample()),encode(sample(),sample()),encode(sample(),sample("3"))):
            with self.assertRaises(ValueError):
                m.decode(raw,["1","2"])

    def test_incomplete_download(self):
        with TemporaryDirectory() as d:
            folder = Path(d)
            with patch.object(m.time,"sleep"),patch.object(m.census,"get",side_effect=[
                    encode(sample())]*5+[encode(sample("2"))]):
                rows = m.read(["1","2"],folder,True,[])
            events = m.logs(folder)
            self.assertTrue(events[3]["split"])
            self.assertEqual(len(events),6)
            self.assertEqual(rows,m.read(["1","2"],folder,False,events))
            with self.assertRaises(ValueError):
                m.read(["2"],folder,False,[])

    def test_duplicate_years_are_removed_before_history(self):
        by = {y:[str(y)] for y in m.census.YEARS}
        by[1981].append("1980")
        out = s.audit(by,({"1980","1982"},{"1983"},{"1984"},{m.key("1985")}))
        self.assertEqual(out["by_year"]["1980"]["flow"],dict(multiple=1))
        self.assertEqual(out["period_counts"],[1,4])
        self.assertFalse(out["above_count"])

    def test_bounded_request(self):
        with self.assertRaises(ValueError):
            m.url(["1","1"])
        with self.assertRaises(ValueError):
            m.url(["invalid"])
        with self.assertRaises(ValueError):
            m.census.interval(date(1990,1,1),date(1990,1,2),None)
