"""Use invented bibliographic fixtures only."""
import unittest,json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import xml.etree.ElementTree as ET
import project_metadata as p
import blind_collect as b
import check_field as cf
import frame_counts as f

def paper(i=42,title="Journal wording patterns for peptide reports across journals",
          abstract="Journal wording reports are concise. "*12,
          who="Anonymous",owner="NOTNLM",kw="Wording of reports"):
    return f"""<PubmedArticle><MedlineCitation><PMID Version="1">{i}</PMID>
    <Article><ArticleTitle>{title}</ArticleTitle><Abstract><AbstractText>{abstract}</AbstractText></Abstract>
    <Language>eng</Language><PublicationTypeList><PublicationType>Journal Article</PublicationType></PublicationTypeList>
    <AuthorList CompleteYN="Y"><Author><LastName>{who}</LastName><ForeName>Test</ForeName><Initials>T</Initials>
      <Identifier Source="ORCID">0000-0000-0000-000X</Identifier>
      <AffiliationInfo><Affiliation>Example desk, Unit 2</Affiliation></AffiliationInfo></Author></AuthorList>
    </Article><MedlineJournalInfo><NlmUniqueID>100X</NlmUniqueID></MedlineJournalInfo>
    <KeywordList Owner="{owner}"><Keyword>{kw}</Keyword></KeywordList></MedlineCitation>
    <PubmedData><ArticleIdList><ArticleId IdType="pubmed">{i}</ArticleId>
    <ArticleId IdType="doi">10.000/a{i}</ArticleId></ArticleIdList></PubmedData></PubmedArticle>"""

def sets(*items):return ("<PubmedArticleSet>"+"".join(items)+"</PubmedArticleSet>").encode()

def project(s):return p.project(ET.fromstring(s),"peptide")

class Words(unittest.TestCase):
    def test_masks(self):
        a,y=project(paper())
        c,z=project(paper(kw="Unrelated vocabulary"))
        self.assertEqual(a,c)
        self.assertEqual(sum(y),2)
        self.assertEqual(sum(z),0)
        self.assertTrue(a["documented"] and a["article"] and a["topic_ok"])
        self.assertEqual(len(a["authors"]),3)
        self.assertEqual(a["x"][0],[0,1,7,12,0])
        self.assertEqual(a["x"][1],[1,1,7,12,1])
        self.assertEqual(a["x"][2],[2,1,8,0,-1])
        for x in ("Anonymous","Example","wording","reports","10.000","0000-0000","100X"):
            self.assertNotIn(x,json.dumps(a))
    def test_missing(self):
        for xml in [paper(owner="NLM"),paper(kw=" "),paper().replace("<KeywordList ", '<KeywordList CompleteYN="N" '),
                    paper().replace("<KeywordList ", '<KeywordList Owner="NOTNLM"><Keyword>z</Keyword></KeywordList><KeywordList ')]:
            r,y=project(xml)
            self.assertFalse(r["documented"])
            self.assertIsNone(y)
    def test_cross_topic(self):
        for x in ("peptide proteins","Peptide enzymes","antibodies","wording"):
            self.assertFalse(project(paper(title=x))[0]["topic_ok"])
    def test_no_labeled_sections(self):
        for a in [paper(abstract="Keywords: alpha"),paper(title="Author Key words: sample"),
                  paper().replace("<AbstractText>",'<AbstractText Label="Index terms">')]:
            self.assertTrue(project(a)[0]["exposed"])
        self.assertFalse(project(paper())[0]["exposed"])
    def test_authors(self):
        r,_=project(paper())
        a,_=project(paper().replace("<ForeName>Test</ForeName>",""))
        self.assertEqual(len(set(a["authors"])&set(r["authors"])),2)
        self.assertEqual(project(paper().replace('CompleteYN="Y"','CompleteYN="N"'))[0]["authors"],[])
        self.assertEqual(project(paper().replace("0000-0000-0000-000X","broken"))[0]["authors"],[])
    def test_identity(self):
        raw=paper().replace("</MedlineCitation>",'<CommentsCorrectionsList><CommentsCorrections><PMID>99</PMID></CommentsCorrections></CommentsCorrectionsList></MedlineCitation>')
        r,_=project(raw)
        self.assertTrue(r["version"])
        self.assertEqual(r["links"],["99"])
        self.assertEqual(r["dois"],[p.fingerprint("10.000/a42")])
    def test_candidates(self):
        self.assertEqual(p.candidate_words(p.normalize("TEST test test abc 33 i peptide ABC x3s co").split()),["test","abc"])
        self.assertTrue(p.OTHER<=p.STOP)

class Projection(unittest.TestCase):
    def test_match(self):
        raw=sets(paper(43),paper(42))
        r,y=p.decode(raw,"peptide",["42","43"])
        self.assertEqual([d["number"] for d in r],["42","43"])
        for invalid in [sets(paper(2),paper(3)),sets(paper(),paper()),sets(paper()),sets("<Unknown/>",paper())]:
            with self.assertRaises(ValueError):p.decode(invalid,"peptide",["42","43"])
    def test_isolation(self):
        ids=["42"]
        r,y=p.decode(sets(paper()),"peptide",ids)
        a,first=b.separate(ids,r,y)
        c,second=b.separate(ids,r,y)
        self.assertEqual(a,c)
        self.assertNotEqual(first,second)
        self.assertNotIn(b'"decisions"',a)
        self.assertEqual(set(json.loads(first)),{"nonce","decisions"})
        self.assertEqual(json.loads(first)["decisions"],y)
        with self.assertRaises(ValueError):b.separate(ids,r,[[1]])
        with self.assertRaises(ValueError):b.separate(ids,r,[None])
    def test_handoff(self):
        with TemporaryDirectory() as temp:
            root=Path(temp)
            front=root/"front"
            back=root/"back"
            front.mkdir()
            back.mkdir()
            log=front/"receipts.jsonl"
            with patch.multiple(b,FEATURES=front,SEALED=back,EVENTS=log),patch.object(b.time,"sleep"),patch.object(b,"retrieve",return_value=sets(paper())) as network:
                events=[]
                a=b.fetch("peptide",2017,["42"],events,True)
                self.assertEqual(len(events),1)
                self.assertEqual(events,b.logs())
                self.assertNotIn("decisions",events[0])
                base=Path.read_bytes
                def restricted(path):
                    if path.parent==back:raise AssertionError("attempted access to target")
                    return base(path)
                with patch.object(Path,"read_bytes",restricted):
                    self.assertEqual(b.fetch("peptide",2017,["42"],events,False),a)
                network.assert_called_once()
                next(p for p in front.iterdir() if p!=log).write_bytes(b"corrupt")
                with self.assertRaises(ValueError):b.fetch("peptide",2017,["42"],events,False)
    def test_failure(self):
        with TemporaryDirectory() as temp:
            root=Path(temp)
            with patch.multiple(b,FEATURES=root,SEALED=root,EVENTS=root/"log"),patch.object(b.time,"sleep"),patch.object(b,"retrieve",side_effect=[TimeoutError(),sets(paper(41))]):
                history=[]
                with self.assertRaises(ValueError):b.fetch("peptide",2018,["42"],history,True)
                self.assertEqual([e["failure"] for e in history],["TimeoutError","ValueError"])
                self.assertEqual(b.logs(),history)
    def test_positions(self):
        for ids in (["-1"],["a"],["42","42"],["4 "*4],[],["01"]):
            with self.assertRaises(ValueError):b.address(ids)
    def test_typed_fields(self):
        for terms in f.TERMS:
            for years in (f.YEARS,(2017,)):
                t=cf.literal(terms,years)
                for name in ("english","haskeyword","hasabstract","journal article"):
                    self.assertNotIn('"'+name+'"[Title]',t)
                self.assertIn('NOT ("protein"[Title] OR "proteins"[Title])',t)

if __name__=="__main__":unittest.main()
