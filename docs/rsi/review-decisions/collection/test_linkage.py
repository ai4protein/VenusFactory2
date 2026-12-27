import unittest
import linkage as l
from prepare_identity import key

def pub(i,title=None,**overrides):
    row={"pmid":str(i),"title":title or key(f"long title {i}"),"year":2020,"links":False,"dois":[]}
    row.update(overrides)
    return row

def prior():
    return ([set() for _ in range(4)],set(),set(),set())

def decide(rows,pool=("_",),history=None):
    return l.classify(rows[0]["title"],[rows[0]["pmid"]] if pool==("_",) else pool,
                      l.index_publications(rows),prior() if history is None else history)[0]

class LinkTests(unittest.TestCase):
    def test_exact(self):
        a=pub(1)
        self.assertEqual(decide([a]),"retain")
        self.assertEqual(decide([a],[]),"unmatched")
        self.assertEqual(decide([a],None),"too_many")
        self.assertEqual(decide([a,pub(2,a["title"])]),"ambiguous")
        with self.assertRaises(ValueError):decide([a,pub(1)])
    def test_doi(self):
        a=pub(1,dois=["a"])
        self.assertEqual(decide([a,pub(2,dois=["a"])]),"doi_collision")
        self.assertEqual(decide([pub(1,dois=["a","b"])]),"multiple_dois")
        self.assertEqual(decide([pub(1,links=True)]),"version")
        self.assertEqual(decide([pub(1,year=2023)]),"outside_years")
        self.assertEqual(decide([pub(1,year=0)]),"outside_years")
    def test_history(self):
        a=pub(1,dois=[key("alias")])
        for i,label in enumerate(["earlier","family","recent","early"]):
            hist=prior()
            hist[0][i].add("1")
            self.assertEqual(decide([a],history=hist),label)
        for pos,item,label in ((1,bytes.fromhex(a["title"]),"title"),(2,key("alias"),"doi"),
                               (3,key("1"),"probe"),(3,a["title"],"probe"),(3,key("alias"),"probe")):
            hist=prior()
            hist[pos].add(item)
            self.assertEqual(decide([a],history=hist),label)
    def test_group_threshold(self):
        for n in (69,70):
            rows=[pub(i+1) for i in range(10*n)]
            q={r["title"]:[r["pmid"]] for r in rows}
            f={str(i):[str(i),[r["title"] for r in rows[10*i:10*i+10]],False] for i in range(n)}
            data={"families":f,"queries":q}
            facts,kept=l.report(data,q,rows,prior())
            self.assertEqual((facts["passed"],len(kept)),(n>=70,10*n))
            f["0"][0]="1"
            facts,_=l.report(data,q,rows,prior())
            self.assertEqual((facts["passed"],facts["components"]),(False,n-1))
            f["0"][0]="0"
            f["1"][1][-1]=f["0"][1][0]
            facts,_=l.report(data,q,rows,prior())
            self.assertEqual((facts["passed"],facts["components"]),(False,n-1))
if __name__=="__main__":
    unittest.main()
