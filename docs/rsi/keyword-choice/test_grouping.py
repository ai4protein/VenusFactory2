import unittest
from collections import Counter
from copy import deepcopy
from unittest.mock import patch
from fractions import Fraction
import grouping as g

def row(i,j=None,topic="antibody"):
    return (topic,2018,dict(number=str(i),article=True,journal=j or f"v{i}",authors=[f"a{i}"],
               dois=[f"d{i}"],version=False,title=g.digest(("t"+str(i)).encode()),abstract=f"s{i}",
               na=51,topic_ok=True,exposed=False,documented=True,x=[[]]*4,links=[]))

def history():
    return ([set()],set(),set(),set())

class Groups(unittest.TestCase):
    def test_proportional(self):
        c=Counter(dict(peptide=5,enzyme=4))
        n=Counter(dict(peptide=1000,enzyme=200))
        self.assertEqual(g.owner(c,n),"enzyme")
        self.assertEqual(g.owner(Counter(dict(peptide=1,antibody=1)),Counter(dict(peptide=1,antibody=1))),"antibody")
    def test_separate(self):
        rows={str(i):row(i,j="v"+str(i%2)) for i in range(1,9)}
        rows["1"][2]["authors"]=["collision"]
        rows["2"][2]["authors"]=["collision"]
        venues,c=g.separate(rows,history())
        self.assertEqual(c["author_keys_across_journals"],1)
        self.assertEqual(c["domains"]["antibody"]["available"],7)
        alt,flow=g.separate(dict(reversed(list(rows.items()))),history())
        self.assertEqual(venues,alt)
        self.assertEqual(c,flow)
    def test_pairs(self):
        for name,stage in (("dois","shared_doi"),("abstract","shared_abstract"),("title","shared_title")):
            data={"1":row(1),"2":row(2)}
            data["1"][2][name]=data["2"][2][name]
            _,c=g.separate(data,history())
            self.assertEqual(c["domains"]["antibody"]["removed"],{stage:2})
    def test_history(self):
        for i,stage in enumerate(("earlier_number","historical_title","historical_doi","probe")):
            h=history()
            r=row(4)
            if i==0:h[0][0].add("4")
            else:h[i].add((None,bytes.fromhex(r[2]["title"]),"d4",r[2]["title"])[i])
            self.assertEqual(g.exclude(r[2],h,g.collisions({"4":r})),stage)
    def test_sizes(self):
        venues={str(i):[str(i)+"-"+str(k) for k in range(n)] for i,n in enumerate([500,450,400,300]+[30]*98+[29,17,14,4])}
        d,counts=g.allocate(venues)
        self.assertEqual((len(d["fit"]),counts["groups"],counts["partial"]),(1000,99,18))
        self.assertFalse(counts["eligible"])
        self.assertEqual(len(d["development"]),40)
        self.assertEqual(len(d["assessment"]),59)
        self.assertEqual(len(set(d["fit"])),1000)
    def test_cutoff(self):
        for m in (99,100,101):
            sizes=[300]*4+[31]*m
            venues={str(i):[f"{i}.{k}" for k in range(n)] for i,n in enumerate(sizes)}
            d,c=g.allocate(venues)
            self.assertEqual(c["eligible"],m>=100)
            self.assertEqual(len(d["assessment"]),min(60,m-40))
            self.assertEqual(c["discarded"],200+m)
            self.assertEqual(d,g.allocate(dict(reversed(list(venues.items()))))[0])
    def test_links(self):
        rows={"1":row(1),"2":row(2)}
        rows["1"][2]["links"]=["2"]
        self.assertEqual(g.exclude(rows["2"][2],history(),g.collisions(rows)),"links")
    def test_closed(self):
        empty={k:dict(fit=[],development=[],assessment=[]) for k in g.DOMAINS}
        empty["antibody"]["fit"]=["10"]
        empty["peptide"]["fit"]=["11"]
        rows={"10":row(10),"11":row(11,topic="peptide")}
        g.check_groups(rows,empty)
        for k in ("journal","authors","title","abstract","dois"):
            changed=deepcopy(rows)
            changed["11"][2][k]=rows["10"][2][k]
            with self.assertRaises(ValueError):g.check_groups(changed,empty)

if __name__=="__main__":unittest.main()
