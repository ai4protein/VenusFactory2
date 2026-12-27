"""Numerical and grouping checks on a miniature bibliography."""
from fractions import Fraction
import io
import itertools
import unittest

import citation_budget as calc
import citation_frame as source


def fixture():
    return [dict(paper=str(i),journal=str(i%16),date="2022-02-01") for i in range(400)]


class Checks(unittest.TestCase):
    def test_alternative_encodings(self):
        blob = "# test\nPDB,ORDINAL,PUBMED_ID\n1abc,0,123\n1abc,1,456\n1abc,2,123\n2abx,0,123\n"
        a = source.read_links(io.StringIO(blob),"csv",{"123"})
        b = source.read_links(io.StringIO(blob.replace(",","\t")),"tsv",{"123"})
        self.assertEqual(a,b)
        self.assertEqual(a[1]["counts"],dict(rows=4,matched_rows=3))
        self.assertEqual(a[1]["pairs"],2)
        self.assertTrue(all(n=="123" and len(key)==64 for n,key in a[0]))

    def test_reject_partial_or_mislabelled_source(self):
        for lines in ([],["# v","x,y,z"],["PDB,ORDINAL,PUBMED_ID","1abc,0,123"],
                      ["# v","PDB,ORDINAL,PUBMED_ID","1abc,0"]):
            with self.assertRaises(ValueError):
                source.read_links(lines,"csv",{"123"})

    def test_order_and_mask(self):
        rows = fixture()
        panels = calc.partition(rows)
        self.assertEqual(panels,calc.partition(list(reversed(rows))))
        group = [{r["journal"] for b in p for r in b} for p in panels]
        self.assertEqual(sum(map(len,group)),len(set.union(*group)))
        self.assertEqual([len(b) for p in panels for b in p],[10]*40)
        for extra in ("hit","link"):
            with self.assertRaises(ValueError):
                calc.partition([{**r,extra:False} for r in rows])

    def test_collisions(self):
        panels = calc.partition(fixture())
        links = [(r["paper"],r["paper"]) for p in panels for b in p for r in b[:5]]
        good = calc.summarize(panels,links)
        self.assertTrue(good["proceed"])
        self.assertEqual(good["tied_dates"],32)
        bad = calc.summarize(panels,links+[(links[0][0],links[-1][0])])
        self.assertFalse(bad["proceed"])
        self.assertEqual((bad["hits"],bad["shared_entries"],bad["connected_panels"]),(200,1,2))
        self.assertFalse(calc.summarize(panels,links[1:])["proceed"])
        with self.assertRaises(ValueError):
            calc.summarize(panels,links+[links[0]])

    def test_random_review_by_enumeration(self):
        for n in range(1,14):
            for m in range(n+1):
                row = calc.opportunity(n,m)
                values = [sum(i<m for i in a) for a in itertools.combinations(range(n),n//5)]
                self.assertEqual(Fraction(row["expectation"]),Fraction(sum(values),len(values)))
                self.assertEqual((row["worst"],row["best"]),(min(values),max(values)))

    def test_necessary_count(self):
        # To lose one expected hit below random review requires at least five hits.
        for size in range(1,100):
            for m in range(min(5,size+1)):
                self.assertFalse(calc.opportunity(size,m)["enough"])
