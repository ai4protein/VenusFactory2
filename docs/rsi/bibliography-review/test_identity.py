from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

import identity_fetch as app


def article(i, ref="0"):
    return f"""<PubmedArticle><MedlineCitation><PMID>{i}</PMID><Article><ArticleTitle>Example only</ArticleTitle>
    <Abstract><AbstractText>Summary here</AbstractText></Abstract>
    <Language>eng</Language><AuthorList><Author><LastName>Example</LastName><ForeName>Abc</ForeName>
    <Initials>A</Initials></Author></AuthorList>
    <PublicationTypeList><PublicationType>Review</PublicationType></PublicationTypeList>
    </Article><MedlineJournalInfo><NlmUniqueID>09</NlmUniqueID></MedlineJournalInfo>
    <KeywordList><Keyword>Other{ref}</Keyword></KeywordList>
    </MedlineCitation><PubmedData><ArticleIdList><ArticleId IdType="pubmed">{i}</ArticleId></ArticleIdList>
    <ReferenceList><Reference><ArticleIdList><ArticleId IdType="doi">10.00/a{ref}</ArticleId>
    <ArticleId IdType="pubmed">{ref}</ArticleId></ArticleIdList></Reference></ReferenceList>
    </PubmedData></PubmedArticle>"""


def bundle(*texts):
    return ("<PubmedArticleSet>"+"".join(texts)+"</PubmedArticleSet>").encode()


class Identity(unittest.TestCase):
    def test_reference_invariance(self):
        a, = app.decode(bundle(article(21,"14")),["21"])
        b, = app.decode(bundle(article(21,"15")),["21"])
        self.assertEqual(a,b)
        self.assertEqual((a["links"], a["dois"], a["version"]), ([],[],False))
        self.assertNotIn(b"Example",app.wire(a))
        self.assertTrue(a["review"] and a["authors"] and a["journal"])

    def test_missing_identity(self):
        rows = app.decode(bundle(article(22)),["21","22"])
        self.assertEqual(app.validate(rows,["21","22"]),1)
        self.assertEqual(rows[0],dict(number="21",missing=True))
        for texts in ((),(article(11),),(article(21),article(21))):
            with self.assertRaises(ValueError):
                app.decode(bundle(*texts),["21"])

    def test_bad_projection(self):
        rows = app.decode(bundle(article(21)),["21"])
        rows[0]["references"] = []
        with self.assertRaises(ValueError):
            app.validate(rows,["21"])

    def test_conflicting_numbers(self):
        edited = article(21).replace('IdType="pubmed">21','IdType="pubmed">22')
        item, = app.decode(bundle(edited),["21"])
        self.assertEqual(item["links"],["22"])
        self.assertTrue(item["version"])

    def test_replay(self):
        with TemporaryDirectory() as d, patch.object(app, "CACHE", Path(d)), \
                patch.object(app,"LOG",Path(d)/"events"), patch.object(app.time,"sleep"), \
                patch.object(app,"retrieve",side_effect=[OSError(),bundle(article(21))]) as call:
            logs = []
            got = app.batch(2012, ["21"], logs, True)
            self.assertEqual(len(logs),2)
            self.assertEqual(logs[0]["failure"],"OSError")
            self.assertEqual(got, app.batch(2012, ["21"], logs, False))
            self.assertEqual(call.call_count,2)
            with self.assertRaises(ValueError):
                app.batch(2012,["21"],logs[1:],False)


if __name__=="__main__":
    unittest.main()
