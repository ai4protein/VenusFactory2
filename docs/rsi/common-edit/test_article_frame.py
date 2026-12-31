"""Artificial citations. No archive, service or original word list is read."""
import random
import unittest
import xml.etree.ElementTree as xml

import abstract_metadata as m
import journal_groups as j


class Reader:
    @staticmethod
    def key(data):
        return m.sha(data.encode())

    @staticmethod
    def serials(raw):
        return ["12345678"] if raw == "1234-5678" else []

    @staticmethod
    def doi(raw):
        return raw.lower()

    @classmethod
    def tags(cls, title, dois, med, pmc):
        return {"t" + cls.key(title)} | {"r" + cls.key(code) for code in med}


def inputs(n=80):
    body = " ".join("word" + str(k) for k in range(n))
    return xml.fromstring(f"""
    <PubmedArticle>
       <MedlineCitation>
        <PMID>101</PMID>
        <Article>
         <Journal><ISSN>1234-5678</ISSN><Title>Group one</Title></Journal>
         <ArticleTitle>An imaginary sentence with more than six different word forms</ArticleTitle>
         <Abstract><AbstractText>{body}</AbstractText>
           <AbstractText Label="Key words">append</AbstractText>
           <AbstractText>KEYWORDS: appendix</AbstractText></Abstract>
         <AuthorList><Author><LastName>Example</LastName><Initials>AB</Initials></Author></AuthorList>
         <Language>eng</Language>
         <ELocationID EIdType="doi">first</ELocationID>
         <PublicationTypeList><PublicationType>Journal Article</PublicationType></PublicationTypeList>
        </Article>
        <KeywordList Owner="NOTNLM"><Keyword>other</Keyword></KeywordList>
        <MeshHeadingList><MeshHeading><DescriptorName>Protein Domains</DescriptorName>
          </MeshHeading></MeshHeadingList>
       </MedlineCitation>
       <PubmedData><ArticleIdList><ArticleId IdType="doi">FIRST</ArticleId></ArticleIdList></PubmedData>
    </PubmedArticle>""")


def articles(sizes):
    result = []
    for n, count in enumerate(sizes):
        for k in range(count):
            key = m.order("article", str(len(result)))
            result.append(dict(venues=[f"id{n}"], key=key, reason="eligible", keys=["t" + key],
                               people=["p" + key], flags=[], number=str(len(result) + 1)))
    return result


class Frame(unittest.TestCase):
    def test_fields(self):
        row = m.describe(inputs(), "101", 2018, Reader)
        self.assertEqual(row["flags"], [])
        self.assertEqual(row["distinct"], 80)
        edited = inputs()
        edited.find(".//Keyword").text = "word1"
        self.assertEqual(row, m.describe(edited, "101", 2018, Reader))
        self.assertEqual(m.describe(inputs(79), "101", 2018, Reader)["flags"], ["short"])
        with self.assertRaises(ValueError):
            m.describe(edited, "102", 2018, Reader)
        edited.find(".//ArticleId").text = "second"
        edited.find(".//PublicationType").text = "Editorial"
        edited.find(".//KeywordList").set("Owner", "NLM")
        edited.find(".//ISSN").text = ""
        edited.find(".//LastName").text = ""
        edited.find(".//Language").text = "other"
        edited.find(".//ArticleTitle").text = "too short"
        self.assertEqual(m.describe(edited, "101", 2018, Reader)["flags"],
                         ["heading", "identifier_conflict", "notice", "no_title", "language", "keywords",
                          "serial", "author"])

    def test_selection(self):
        words = m.p.pairing.occurrences(["Alpha \uff21\uff4c\uff50\uff48\uff41"] + [f"t{k} t{k} 123" for k in range(119)])
        picks = m.pick("202", words)
        self.assertEqual(len(picks), 80)
        self.assertTrue(all(k % 2 == 0 for k in picks))
        self.assertEqual(picks, m.pick("202", words))
        self.assertNotEqual(picks, m.pick("302", words))

    def test_exclusions(self):
        block = articles([6])
        block[1]["keys"].append(block[2]["keys"][0])
        block[1]["flags"] = ["no_title"]
        old = {k: [] for k in ("identities", "expanded", "additional", "web")}
        old["web"] = block[0]["keys"]
        hist = {k: set() for k in m.p.screen_index.ORDER[1:]}
        hist["first_input"] = set(block[3]["keys"])
        table = m.exclude(block, old, hist)
        self.assertEqual([x["reason"] for x in table],
                         ["web", "no_title", "duplicate", "first_input", "eligible", "eligible"])
        self.assertEqual(m.summary(table)["multiple"], 1)
        self.assertEqual(m.summary(table)["any_match"]["duplicate"], 2)

    def test_bridge(self):
        records = articles([3, 4, 21])
        records[0].update(venues=["id0", "bridge"], reason="short")
        records[5].update(venues=["id1", "bridge"])
        groups, exposed, summary = j.pairing(records, ["id0"])
        self.assertEqual(len(groups), 2)
        self.assertEqual(summary["unpaired"], 1)
        self.assertEqual(summary["capped"], 8)
        self.assertEqual(len(exposed), 1)
        self.assertEqual(len(groups[next(iter(exposed))]), 3)

    def test_conservation(self):
        rows = articles([4] * 128)
        old = dict(venues=[f"id{n}" for n in range(19)], people=[])
        first, counts = j.allocate(rows, old)
        self.assertTrue(counts["capacity"])
        self.assertEqual(counts["discarded"]["unused_teaching"], 1)
        self.assertEqual(counts["pairs"], 255)
        self.assertEqual(counts["journals"], 128)
        random.Random(77).shuffle(rows)
        self.assertEqual((first, counts), j.allocate(rows, old))
        for field in j.TRAIN:
            self.assertEqual(counts["roles"][field]["pairs"], j.TRAIN[field])
        self.assertEqual({k: counts["roles"][k]["journals"] for k in j.HOLD}, {"keyword": 48, "title": 48})
        ref = dict(old, people=[x["people"][0] for x in rows])
        second, reduced = j.allocate(rows, ref)
        self.assertFalse(reduced["capacity"])
        self.assertEqual(reduced["unmet"], ["keyword_sensitivity", "title_sensitivity"])
        self.assertEqual([r["target"] for r in first], [r["target"] for r in second])

    def test_stops(self):
        for sizes in ([], [5], [1] * 500, [500] * 5):
            _, totals = j.allocate(articles(sizes), {"venues": [], "people": []})
            self.assertFalse(totals["capacity"])
        rows = articles([4] * 128)
        old = {"venues": [f"id{x}" for x in range(120)], "people": []}
        _, totals = j.allocate(rows, old)
        self.assertIn("keyword_primary", totals["unmet"])
        self.assertGreater(totals["discarded"]["prior_journal_pairs"], 0)
        with self.assertRaises(ValueError):
            j.allocate(rows + [rows[-1]], old)


if __name__ == "__main__":
    unittest.main()
