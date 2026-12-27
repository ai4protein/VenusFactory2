import unittest
from catalogue import parse_rows,partition,Entry

def xml():
    return b"""<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>44</PMID>
    <Article><Journal><JournalIssue><PubDate><Year>2026</Year></PubDate></JournalIssue></Journal>
    <ArticleTitle>Test</ArticleTitle><Language>eng</Language><Abstract>
    <AbstractText NlmCategory="BACKGROUND">A <i>protein</i>.</AbstractText>
    <AbstractText NlmCategory="RESULTS">Two proteins.</AbstractText>
    <AbstractText NlmCategory="CONCLUSIONS">Not lipoproteins.</AbstractText>
    </Abstract></Article><MedlineJournalInfo><ISSNLinking>9876-543X</ISSNLinking></MedlineJournalInfo>
    </MedlineCitation><PubmedData><History><PubMedPubDate PubStatus="entrez">
    <Year>2026</Year><Month>01</Month><Day>20</Day></PubMedPubDate></History></PubmedData>
    </PubmedArticle></PubmedArticleSet>"""

def parse(data):
    return parse_rows(data,["44"],1,lambda t,m,l:(t,l))[0]

class Corpus(unittest.TestCase):
    def test_markup(self):
        _,s,x=parse(xml())
        self.assertEqual(s,"kept")
        self.assertEqual(x.projection,("A protein. Two proteins. Not lipoproteins.",(0,1)))

    def test_reject(self):
        for a,b,s in [(b"Two",b"Results: Two","heading"),(b"RESULTS",b"UNKNOWN","categories"),
                      (b"eng",b"deu","language"),(b"9876",b"99","journal"),
                      (b"01</Month>",b"02</Month>","creation"),(b"protein",b"preprotein","mention")]:
            self.assertEqual(parse(xml().replace(a,b))[1],s)
    def test_integrity(self):
        with self.assertRaises(ValueError):parse(xml().replace(b"44",b"45"))
        with self.assertRaises(ValueError):parse(b"<!ENTITY"+xml())
    def test_repeat(self):
        x=parse(xml())
        self.assertEqual(partition([x,x])[1]["flow"],dict(duplicate=2))
    def test_threshold(self):
        rows=[([n],"kept",Entry(n%2+1,1,str(n//8),str(n),())) for n in range(512)]
        self.assertTrue(partition(rows)[1]["eligible"])
        self.assertFalse(partition(rows[:-1])[1]["eligible"])
    def test_books(self):
        book=b"<PubmedBookArticle><BookDocument><PMID>45</PMID></BookDocument></PubmedBookArticle>"
        data=xml().replace(b"</PubmedArticleSet>",book+b"</PubmedArticleSet>")
        rows=parse_rows(data,["44","45"],1,lambda *a:())
        self.assertEqual(rows[-1][1],"book_no_journal")
        with self.assertRaises(ValueError):parse_rows(data,["44","46"],1,lambda *a:())

    def test_mask(self):
        a,b=xml().replace(b"Two",b"2"),xml().replace(b"Two",b"5")
        self.assertEqual(dict(parse(a)[0])["body"],dict(parse(b)[0])["body"])
