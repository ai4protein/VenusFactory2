import unittest
from xml.etree import ElementTree as ET
import acquire as a
from catalogue import Entry


def paper(label):
    return ET.fromstring(f"<PubmedArticle><MedlineCitation><Article><AuthorList><Author>{label}</Author></AuthorList></Article></MedlineCitation></PubmedArticle>")


def series(days):
    return [Entry(8,d,"journal",str(i),()) for i,d in enumerate(days)]


class Extraction(unittest.TestCase):
    def test_names(self):
        p=paper("<LastName>Fictitious</LastName><ForeName>Test Name</ForeName><Initials>TN</Initials>")
        q=paper("<LastName>Fictitious</LastName><Initials>TN</Initials>")
        self.assertTrue(a.authors(p).robust)
        self.assertTrue(a.authors(q).incomplete)
        self.assertEqual(a.authors(p).weak,a.authors(q).weak)
        self.assertFalse(a.authors(q).robust)
        self.assertTrue(a.authors(paper("<CollectiveName>Test group</CollectiveName>")).robust)
        self.assertTrue(a.authors(paper('<Identifier Source="ORCID">0000-0000-0000-000X</Identifier>')).robust)
    def test_dates(self):
        self.assertFalse(a.select(series([1]*8))[0])
        self.assertFalse(a.select(series(range(1,8)))[0])
        group,status=a.select(series([1,1,1,2,3,3,4,4,5,5,6])[::-1])
        self.assertEqual(status,"chosen")
        self.assertEqual([v.day for v in group],[1,1,2,3,4,4,5,6])
    def test_connected(self):
        self.assertEqual(a.clusters([{1,2},{3},{4},{2,3},{8},{8,4}]),[0,0,1,0,1,1])
        self.assertEqual(a.clusters([]),[])
    def test_removals(self):
        docs=series(range(1,13))
        rows=[([("k",v.rank)],"kept",v) for v in docs]
        authors={v.rank:a.Names({v.rank},{v.rank},False) for v in docs}
        authors["3"]=a.Names(set(),set(),True)
        rows.append(([("k","2")],"language",None))
        ref=(set(),{("k","0")},{"1"},{"5"})
        g,f,flow=a.extract(ref,rows,authors)
        self.assertEqual(flow["records"],dict(duplicate=2,prior_record=1,prior_author=1,no_author=1,kept=8))
        self.assertEqual(flow["n"],1)
        self.assertFalse(f[0]["strict"])
        self.assertEqual(a.extract(({"journal"},*ref[1:]),rows,authors)[2]["n"],0)
