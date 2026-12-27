import unittest
import xml.etree.ElementTree as ET
from catalogue import Entry
from test_catalogue import xml
import pilot as p


def article(j,m,d,k):
    return Entry(m,d,j,str(k),(((1,2),),(1,)))


def group(j="x"):
    return tuple(article(j,m,1,n) for m in range(3,7) for n in range(2))


class TestPilot(unittest.TestCase):
    def test_dates(self):
        self.assertEqual(p.windows(group()[::-1]),(group(),"used"))
        self.assertEqual(p.windows(group()[1:]),((),"few"))
        same=tuple(article("x",m,1,n) for m in (3,6) for n in range(4))
        self.assertEqual(p.windows(same),((),"same_day"))
        ok=same+tuple(article("x",m,8,n) for m in (3,6) for n in range(2))
        self.assertEqual(p.windows(ok)[1],"used")
    def test_reject_collision(self):
        rows=[([(j,n)],"kept",v) for j in range(64) for n,v in enumerate(group(str(j)))]
        self.assertTrue(p.cohort(rows)[1]["eligible"])
        self.assertEqual(p.cohort(rows)[1],p.cohort(rows[::-1])[1])
        vs,f=p.cohort(rows+[([(0,0)],"invalid",None)])
        self.assertEqual(f["records"]["duplicate"],2)
        self.assertFalse(f["eligible"])
        with self.assertRaises(ValueError):p.measure(vs)
    def test_residue(self):
        for value in ("[Methods] content","3) Results: text","Background and aims: x",
                      "METHODS/RESULTS\uff1a dummy","Survey: text","(2) Materials and Methods: x"):
            e=ET.Element("x",Label="SURVEY")
            e.text=value
            self.assertTrue(p.residue(e),value)
    def test_conflict(self):
        data=xml().replace(b"<ArticleTitle>",b'<ELocationID EIdType="doi">abC</ELocationID><ArticleTitle>')
        data=data.replace(b"<History>",b'<ArticleIdList><ArticleId IdType="doi">DEF</ArticleId></ArticleIdList><History>')
        marks,r,item=p.parse(data,["44"],1)[0]
        self.assertEqual(r,"conflicting_doi")
        self.assertIsNone(item)
        self.assertEqual(sum(m[0]=="doi" for m in marks),2)
        self.assertEqual(p.parse(data.replace(b"DEF",b"ABC"),["44"],1)[0][1],"kept")
    def test_prediction_does_not_see_labels(self):
        a=xml()
        b=a.replace(b"RESULTS",b"q").replace(b"BACKGROUND",b"RESULTS").replace(b'"q"',b'"BACKGROUND"')
        (x,y),(z,w)=[p.parse(v,["44"],1)[0][2].projection for v in (a,b)]
        self.assertNotEqual(y,w)
        self.assertEqual(x,z)
        for m in p.MODELS:
            self.assertEqual(p.predict(x,m),p.predict(z,m))
    def test_boundary(self):
        self.assertEqual(p.predict(((19,40),(33,40)),65)[0],0)
        self.assertEqual(p.predict(((18,40),(34,40)),65)[0],-1)
        with self.assertRaises(ValueError):p.predict(((10,40),(32,41)),65)
        self.assertEqual(p.coordinates(10,[(0,4),(6,10)]),((4,20),(16,20)))
    def test_cost(self):
        papers=((((65,100),(66,100)),(1,0)),(((1,10),),(0,)))
        v=p.score(papers)
        self.assertEqual(v["positive"],1)
        self.assertEqual(v["by_method"][-1],[0,1,2,.5])
        self.assertEqual(v["by_method"][1][:3],[1,1,1])
        self.assertAlmostEqual(v["by_method"][1][3],(.1**2+(.1+.8*34/35)**2)/2+.1**2)
        self.assertEqual(v["disagree"][-1],1)
    def test_aggregate(self):
        d=p.measure([group(str(z)) for z in range(64)])
        self.assertEqual(len(d),64)
        self.assertTrue(all(len(v)==4 for v in d))
        self.assertEqual(set(d[0][0]),{"positive","by_method","disagree"})
