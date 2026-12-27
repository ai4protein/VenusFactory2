import unittest
import capacity as c
from unittest.mock import patch

def cases(i=1,k=10,rev="Protein group",prefix=None):
    cd=f"CD{i:06d}"
    prefix=prefix or cd
    return [(f"https://invalid.test/x.{cd}.pub2",f"{rev} {i}",f"An anonymous long example for the publication {prefix} {j}") for j in range(k)]

def run(rows,old=()):
    return c.screen(rows,old)

class Tests(unittest.TestCase):
    def test_distinct(self):
        x=cases()
        self.assertEqual(0,run(x[:9]*8)["eligible"])
        self.assertEqual(1,run(x*3)["eligible"])
    def test_ids(self):
        self.assertEqual(run(cases(),{"cd000001"})["topics"],0)
        for a in ["CD0123456","A.CD000001.CD000002","","CD000001a","CD0000","acd123456"]:
            self.assertEqual(10,run([(a,q,p) for _,q,p in cases()])["unknown_address_rows"])
    def test_flags(self):
        self.assertEqual(1,run(cases(rev="PEPTIDES"))["eligible"])
        self.assertEqual(0,run(cases(rev="PEPTIDES"))["literal_eligible"])
        self.assertEqual(0,run(cases(rev="Nonprotein"))["eligible"])
        self.assertEqual(0,run(cases(rev="hormones"))["topics"])
        self.assertEqual(1,run(cases(rev="pROteinS"))["literal_topics"])
        self.assertEqual(0,run(cases()+cases(rev="Immunoglobulins"))["consistent"])
    def test_lengths(self):
        for title in ["word"*20,"a b c d e","  ","1 2 3 "+"X"*55]:
            self.assertEqual(run(cases(k=9)+[(*cases()[0][:2],title)])["eligible"],0)
    def test_links(self):
        r=run(cases()+cases(2,prefix="CD000001")+cases(3)+cases(2,prefix="CD000003"))
        self.assertEqual((r["components"],r["largest"],r["shared_families"],r["shared_titles"]),(1,3,3,20))
        r=run([*(cases()),*((a,"Protein group 1",p) for a,_,p in cases(2))])
        self.assertEqual((r["components"],r["shared_titles"]),(1,0))
    def test_ceilings(self):
        for n in (29,30,69,70):
            r=run([x for i in range(n) for x in cases(i,prefix="collision")])
            self.assertEqual((r["pilot_ceiling"],r["shared_ceiling"]),(n>=70,n>=30))
    def test_insensitive(self):
        class Row:
            def __init__(self,abc):
                self.x=dict(zip((1,2,6),abc))
            def __len__(self):
                return 9
            def __getitem__(self,i):
                return self.x[i]
        from contextlib import nullcontext
        from io import BytesIO
        class Fake:
            def infolist(self):return range(1)
            def open(self,_):return BytesIO()
        with patch.object(c,"verify"),patch.object(c.zipfile,"ZipFile",return_value=nullcontext(Fake())),patch.object(c.csv,"reader",return_value=iter([c.COLS,*map(Row,cases())])):
            self.assertEqual(run(c.projections()),run(cases()))
    def test_anchors(self):
        self.assertEqual(len(c.WORDS),28)
        self.assertEqual(len(c.old()),90)
if __name__=="__main__":
    unittest.main()
