import unittest,json
from unittest.mock import patch
from test_capacity import cases
import prepare_identity as p
import lookup as m
S="an anonymous long example for the publication field"
T=["example","long","title"]

def paper(i=42,year=2014,links=False):
    return f"""<PubmedArticle><MedlineCitation><PMID>{i}</PMID>
        <Article><ArticleTitle>A <i>Title</i>!</ArticleTitle><Journal><JournalIssue>
        <PubDate><Year>{year}</Year></PubDate></JournalIssue></Journal>
        <ELocationID EIdType="doi">doi:10.123/a</ELocationID></Article>
        {'<CommentsCorrectionsList><CommentsCorrections/></CommentsCorrectionsList>' if links else ''}
        </MedlineCitation></PubmedArticle>"""

def xml(*items):
    return ("<PubmedArticleSet>"+"".join(items)+"</PubmedArticleSet>").encode()

class TestIdentity(unittest.TestCase):
    def test_minimize(self):
        self.assertEqual(p.terms("abc def ghi"),[])
        self.assertEqual(p.terms("alpha beta zeta gamma"),["alpha","gamma","beta"])
        self.assertEqual(p.terms("abc def ghi a"),["abc","def","ghi"])
        self.assertFalse(p.terms("a 12345 and x 34"))
        self.assertNotIn("and",p.terms(S+" and"))
        self.assertTrue(set(p.terms(S))<set(S.split()))
    def test_alias(self):
        h=p.key("protein group 1")
        ref=[dict(cds=[],titles=[[h,[]]])]
        self.assertEqual(p.prepare(cases(),set(),set(),set(),ref)[1]["overlap"],1)
        self.assertEqual(p.prepare(cases(),set(),set(),set(),[])[1]["eligible"],1)
        self.assertEqual(p.prepare(cases(),set(),set(),{"cd000001"},[])[1]["eligible"],0)
        self.assertEqual(p.prepare(cases(),set(),set(),set(),[dict(cds=["cd000001"],titles=[])])[1]["eligible"],0)
    def test_controls(self):
        with self.assertRaises(ValueError):p.prepare(cases()+cases(rev="other"),set(),set(),set(),[])
        x=p.key(p.normalize(cases()[0][2]))
        for old,probes in ((set(),{x}),({bytes.fromhex(x)},set())):
            self.assertEqual(p.prepare(cases(),old,probes,set(),[])[1]["eligible"],0)
    def test_length(self):
        q={str(i):[c*30 for c in "abcdef"] for i in range(200)}
        groups=list(m.batches(q))
        self.assertEqual([k for g in groups for k in g],sorted(q))
        for g in groups:
            self.assertLessEqual(len(g),12)
            self.assertLessEqual(len(m.request("esearch",[q[k] for k in g])),1850)
    def test_malformed(self):
        for row in (["a"],["abc","def","Xyz"],T+["hello&"],T+["123"]):
            with self.assertRaises(ValueError):m.request("esearch",[row])
        for ids in (["a"],[],["0"],["3&"]):
            with self.assertRaises(ValueError):m.request("efetch",ids)
    def test_search(self):
        def read(d):
            return m.decode("esearch",[T],json.dumps({"esearchresult":d}))
        record={"count":"2","idlist":["13","2"]}
        self.assertEqual(read(record)["ids"],["2","13"])
        self.assertEqual(read(dict(record,errorlist={"phrasesnotfound":["x"]}))["missing_terms"],1)
        for k in (dict(record,idlist=["3","3"]),dict(record,count="3"),dict(record,errorlist={"fieldsnotfound":["x"]})):
            with self.assertRaises(ValueError):read(k)
    def test_projection(self):
        out=m.decode("efetch",["42","43"],xml(paper(43,links=True),paper()))
        self.assertEqual(out[0],dict(pmid="42",title=p.key("a title"),dois=[p.key("10.123/a")],year=2014,links=False))
        self.assertTrue(out[1]["links"])
        with self.assertRaises(ValueError):m.decode("efetch",["42"],xml(paper(3)))
        with self.assertRaises(ValueError):m.decode("efetch",["42","43"],xml(paper(),paper()))
    def test_bisect(self):
        calls=[dict(total=181,ids=[]),dict(total=201,ids=[]),dict(total=2,ids=["1","3"])]
        index={}
        ids=set()
        with patch.object(m,"get",side_effect=calls):
            m.identify(["a","b"],{"a":T,"b":T},{},False,index,ids)
        self.assertEqual(index,{"a":None,"b":["1","3"]})
        self.assertEqual(ids,{"1","3"})

if __name__=="__main__":unittest.main()
