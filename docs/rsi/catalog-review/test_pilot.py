"""Small synthetic checks of the coverage design."""
import unittest
from fractions import Fraction as Q
from itertools import product
from unittest.mock import patch
import intake
import pilot as p


class Screen(unittest.TestCase):
    def test_errors(self):
        for row in product(range(4),repeat=4):
            probs = [Q(1,4),Q(row[0]+1,5)]
            expected = [[(h*(1-v)**2+(3-h)*v**2)*400 for v in probs] for h in row[1:]]
            self.assertEqual(p.errors(row), expected)
            self.assertNotIn(0,p.evidence([row])[0])

    def test_direction(self):
        rows = [[0,1,0,0],[0,1,3,0],[3,0,3,0],[3,0,0,0]]
        result = p.support(rows, list(range(4)))
        self.assertEqual(result["transitions"],[[1,1],[1,1]])
        self.assertFalse(result["advance"])

    def test_shifts(self):
        for n in range(2,36):
            order = p.shifts(range(n),"fixture")
            self.assertEqual(sorted(order),list(range(n)))
            self.assertFalse(any(i==j for i,j in enumerate(order)))
        self.assertFalse(p.support([],[])["advance"])

    def test_literal_filter(self):
        def outcome(s):
            return intake.fields({"title":s},2009)[-1]
        for s in ("Protein","pRoTeIns","Pre-protein!", "only protein."):
            self.assertEqual(outcome(s),1)
        for s in ("proteinase", "xproteins", "protein2","_protein"):
            self.assertEqual(outcome(s),0)

    def test_metadata(self):
        def row(n):
            return intake.fields(dict(id=str(n),title="Example "+str(n),doi="10/test/"+str(n),
                journalIssn="2356",journalTitle="Outlet",authorString="Sample X, Author Y.",
                firstPublicationDate="2009-02-01"),2009)
        a, b = row(1), row(2)
        _, stats = intake.eligible([a,a,b])
        self.assertEqual(stats["records"],{"duplicate":2,"kept":1})
        self.assertEqual(intake.eligible([(*a[:3],"2008-02-01",*a[4:])])[1]["records"],{"date":1})

    def test_repeat(self):
        rows = [(f"2009-01-{i:02d}", str(i), ("shared",str(i)), int(i>3)) for i in range(1,13)]
        same_day = (rows[0][0], "11", ("extra","people"),0)
        self.assertEqual(intake.extract([same_day]+rows)[0],[0,3,3,3])
        rows[1] = (*rows[1][:2], rows[0][2],1)
        self.assertIsNone(intake.extract(rows))

    def test_component(self):
        self.assertEqual(intake.groups([{1},{2},{2,3},{3,1},{4}]),[0,0,0,0,4])

    @patch("intake.log")
    def test_cursor(self,log):
        a = intake.fields(dict(id="28",title="Protein"),2010)
        changed = (*a[:-1],0)
        self.assertEqual(intake.reconcile([a,a],1,"mock",2010),[a])
        for rows,n in [([a,changed],1),([a,a],2),([intake.fields({},2008)],1)]:
            with self.assertRaises(ValueError):
                intake.reconcile(rows,n,"mock",2010)

    @patch("intake.log")
    @patch("intake.a.fetch")
    def test_duplicate_response(self,fetch,log):
        fetch.return_value = b'{"hitCount":2,"resultList":{"result":[{"id":"7","source":"MED"},{"id":"7","source":"MED"}]}}'
        with self.assertRaises(ValueError):
            intake.records(2009,"mock")
