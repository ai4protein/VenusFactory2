import unittest
from test_masking import project,paper
from project_metadata import fingerprint

class Tests(unittest.TestCase):
    def test_article_id_origin(self):
        for own in (True,False):
            for wrapped in (True,False):
                for i in (1,2):
                    x=paper(i)
                    if not own:x=x.replace(f'<ArticleId IdType="doi">10.000/a{i}</ArticleId>',"")
                    refs='<ReferenceList><Reference><ArticleIdList><ArticleId IdType="doi">10.000/other</ArticleId></ArticleIdList></Reference></ReferenceList>'
                    if wrapped:refs="<ReferenceList>"+refs+"</ReferenceList>"
                    x=x.replace("</PubmedData>",refs+"</PubmedData>")
                    self.assertEqual(project(x)[0]["dois"],[fingerprint("10.000/a"+str(i))] if own else [])
    def test_locations(self):
        x=paper().replace("<Language>",'<ELocationID EIdType="doi">doi:10.000/A42</ELocationID><Language>')
        self.assertEqual(len(project(x)[0]["dois"]),1)
        self.assertEqual(len(project(x.replace("A42","b42"))[0]["dois"]),2)
    def test_journal(self):
        self.assertIsNone(project(paper().replace("</NlmUniqueID>","</NlmUniqueID><NlmUniqueID>9</NlmUniqueID>"))[0]["journal"])
    def test_abstract(self):
        for x in (paper().replace("<Abstract>",'<Abstract xml:lang="nl">'),
                  paper().replace("<Language>","<Language>deu</Language><Language>"),
                  paper().replace("<Abstract>",'<Abstract/><Abstract>')):
            self.assertFalse(project(x)[0]["article"])
    def test_normalized_headings(self):
        for x in (paper(abstract="\uff2beywords\uff1a sample"),
                  paper(abstract="Author Key</AbstractText><AbstractText>words: sample"),
                  paper(abstract="index terms: sample")):
            self.assertTrue(project(x)[0]["exposed"])

if __name__=="__main__":unittest.main()
