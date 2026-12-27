"""Synthetic tests for the bibliography and the private projection."""
import gzip
import io
import unittest

import index_frame as f
import scope_sample as s
import scope_report as r


class Audit(unittest.TestCase):
    def test_identifiers_only(self):
        simple = b"ignore\tPubMed_ID\tignore\nx\t12, 3\ta\nx\t3\tb\n"
        stream = f.Counted(io.BytesIO(gzip.compress(simple)))
        self.assertEqual(f.project(gzip.GzipFile(fileobj=stream)), ["3", "12"])
        for value in (b"", simple+b"z\t-\tx\n", b"PubMed\tPubMed\n", simple+b"x\t2\n"):
            self.assertRaises(ValueError, f.project, io.BytesIO(value))

    def test_branch(self):
        def record(k, code):
            return (f"<DescriptorRecord><DescriptorUI>{k}</DescriptorUI><TreeNumberList>"
                    f"<TreeNumber>{code}</TreeNumber></TreeNumberList></DescriptorRecord>")
        stream = ("<DescriptorRecordSet>"+record("D011506","D12.776")+record("x","D12.776.2")+
                  record("z","D12.7768")+"</DescriptorRecordSet>").encode()
        self.assertEqual(s.hierarchy(gzip.compress(stream)), ["D011506","x"])

    def test_projection(self):
        item = b"""<PubmedArticle><MedlineCitation IndexingMethod="Manual" Status="MEDLINE">
        <PMID>1</PMID><Article><Language>eng</Language>
        <ArticleTitle>Anonymous protein example</ArticleTitle><Abstract>private</Abstract>
        <ELocationID EIdType="doi">doi: 10.000/a</ELocationID></Article>
        <MeshHeadingList><MeshHeading><DescriptorName UI="opaque">hidden</DescriptorName>
        </MeshHeading></MeshHeadingList><MedlineJournalInfo><NlmUniqueID>internal</NlmUniqueID>
        </MedlineJournalInfo></MedlineCitation></PubmedArticle>"""
        def run(raw):
            return s.project(b"<PubmedArticleSet>"+raw+b"</PubmedArticleSet>", ["2","1"], {"opaque"})
        rows = run(item)
        for value in (b"private",b"Anonymous",b"opaque",b"hidden",b"internal",b"10.000"):
            self.assertNotIn(value, s.encoded(rows))
        self.assertTrue(rows[0]["missing"])
        self.assertTrue(rows[1]["literal"] and rows[1]["protein"])
        self.assertEqual(rows[1]["doi"], [s.key("10.000/a")])
        self.assertRaises(ValueError, run, item+item)
        self.assertRaises(ValueError, run, item.replace(b">1<",b">3<"))
        prior = tuple(set() for _ in range(5))
        self.assertEqual(r.report(rows, prior)["flow"], {"unavailable":1,"included":1})
        prior[4].add(rows[1]["venue"])
        self.assertEqual(r.report(rows, prior)["nested"]["all"]["fresh"]["count"], 0)
        many = rows+[dict(rows[1], protein=False, number="4")]
        self.assertEqual(r.report(many, prior)["flow"]["shared_title"], 1)
        prior[2].update(rows[1]["doi"])
        self.assertEqual(r.report(rows, prior)["flow"]["earlier_doi"], 1)
        prior[1].add(bytes.fromhex(rows[1]["title"]))
        self.assertEqual(r.report(many, prior)["flow"]["earlier_title"], 1)
