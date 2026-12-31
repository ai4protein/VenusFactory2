"""Synthetic JSON records test the mapping without asking for any real match."""
from copy import deepcopy
import unittest

import metadata_fields as m


class Reader:
    @staticmethod
    def key(value):
        return m.sha(value.encode())

    @staticmethod
    def serials(raw):
        return ["00000000"] if raw == "0000-0000" else []

    @classmethod
    def tags(cls, title, dois, med, pmc=()):
        result = {"t" + cls.key(title)} if title else set()
        for namespace, values in (("d", dois), ("r", med), ("p", pmc)):
            result.update(namespace + cls.key(q) for q in values if q)
        return result


DAY = "2021-07-09"


def article(number="101", n=80):
    body = " ".join("word" + str(k) for k in range(n - 2)) + " Protein proteins"
    return dict(id=number, pmid=number, source="MED", doi="ED", pmcid="PMC23",
                fullTextIdList=dict(fullTextId=["PMC23", "OTH1"]), language="eng", firstPublicationDate=DAY,
                journalInfo=dict(journal=dict(title="Journal two", isoabbreviation="J Two",
                                 medlineAbbreviation="J Two", essn="0000-0000", nlmid="000")),
                authorList=dict(author=[dict(lastName="B", initials="A")]),
                pubTypeList=dict(pubType=["Journal Article", "Other"]), title="The first word0 here and word5 at word17",
                abstractText=body, keywordList=dict(keyword=["word4", "Word6 and PROTEINS"]))


def read(item):
    return m.describe(item, "101", DAY, Reader)


class Metadata(unittest.TestCase):
    def test_fields(self):
        item = article()
        row = read(item)
        self.assertEqual(row["flags"], [])
        self.assertEqual(row["distinct"], 80)
        self.assertEqual(row["people"], [Reader.key("author/b a")])
        self.assertEqual(len(row["venues"]), 4)
        self.assertEqual(len(row["keys"]), 4)
        self.assertEqual(read(article(n=79))["flags"], ["short"])
        item["keywordList"]["keyword"] = ["Other"]
        self.assertEqual(read(item), row)
        item["authorList"]["author"].append(deepcopy(item["authorList"]["author"][0]))
        self.assertEqual(read(item), row)
        with self.assertRaises(ValueError):
            read(dict(item, id="102"))

    def test_eligibility(self):
        item = article()
        item.update(title="two words", language="spa", firstPublicationDate="2021-07-10",
                    journalInfo={}, authorList={}, keywordList={}, pubTypeList=dict(pubType=["Editorial"]))
        item["fullTextIdList"]["fullTextId"].append("PMC4")
        item.pop("abstractText")
        self.assertEqual(read(item)["flags"], list(m.CHECKS))
        self.assertEqual(read(dict(article(), language="English"))["flags"], [])
        for field in ("essn", "title"):
            entry = article()
            entry["journalInfo"]["journal"].pop(field)
            self.assertEqual(read(entry)["flags"], ["serial"])
        item = dict(article(), authorList={"author": [{"lastName": "A"}]})
        self.assertEqual(read(item)["flags"], ["author"])

    def test_issue_links(self):
        for kind in ("retraction in", "CorrectedAndRepublishedIn", "ERRATUM", "Expression of concern", ""):
            data = dict(article(), commentCorrectionList={"commentCorrection": [{"type": kind}]})
            self.assertEqual(read(data)["flags"], ["notice"])
        item = dict(article(), commentCorrectionList={"commentCorrection": [{"type": "Comment in"}]})
        self.assertEqual(read(item)["flags"], [])
        item["pubTypeList"]["pubType"].append("Retraction of Publication")
        self.assertEqual(read(item)["flags"], ["notice"])

    def test_topic_and_markers(self):
        item = article(n=87)
        body = item["abstractText"].rsplit(" Protein", 1)[0]
        for suffix in (" preprotein", "x proteins2", " <h4>proteins</h4>", " Keywords: protein"):
            self.assertEqual(read(dict(item, abstractText=body + suffix))["flags"], ["topic"])
        for suffix in (" PROTEINS.", " Protein!", " <b>pro</b>tein", " Ｐｒｏｔｅｉｎ"):
            self.assertEqual(read(dict(item, abstractText=body + suffix))["flags"], [])

    def test_no_paper_text_in_record(self):
        row = read(article())
        self.assertFalse(set(row) & {"title", "keywordList", "abstractText", "authorList"})
        self.assertNotIn("word17", str(row))
        self.assertEqual(read(dict(article(), keywordList={"keyword": ["  ", "<b></b>"]}))["flags"], ["keywords"])
        with self.assertRaises(ValueError):
            read(dict(article(), keywordList={"keyword": "term"}))


if __name__ == "__main__":
    unittest.main()
