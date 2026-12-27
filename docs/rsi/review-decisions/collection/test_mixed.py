import unittest
from test_lookup import xml,paper
import mixed

class Tests(unittest.TestCase):
    book="<PubmedBookArticle><BookDocument><PMID>3</PMID><ArticleTitle>An anonymous title</ArticleTitle></BookDocument></PubmedBookArticle>"
    def test_mixed(self):
        with mixed.adapter():
            raw=xml(paper(),self.book)
            ordinary=mixed.w.decode("efetch",["3","42"],raw)
            self.assertEqual(ordinary[1],mixed.original("efetch",["42"],xml(paper()))[0])
            self.assertTrue(ordinary[0]["links"])
            self.assertEqual(ordinary[0]["year"],0)
            self.assertTrue(mixed.r.decode("efetch",["3","42"],raw)[0]["marked"])
        self.assertIs(mixed.w.decode,mixed.original)
        self.assertIs(mixed.r.decode,mixed.expanded)
    def test_unknown(self):
        for x in ["<X/>",self.book.replace("3","4"),""]:
            with self.assertRaises(ValueError):mixed.decode("efetch",["3"],xml(x))
    def test_containment(self):
        self.assertEqual(mixed.decode("efetch",["42"],xml(paper())),mixed.original("efetch",["42"],xml(paper())))
        with self.assertRaises(ValueError):mixed.original("efetch",["3"],xml(self.book))
if __name__=="__main__":unittest.main()
