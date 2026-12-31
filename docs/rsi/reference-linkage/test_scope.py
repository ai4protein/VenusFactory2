import unittest
from urllib.parse import parse_qs

import scope as s


class Scope(unittest.TestCase):
    def test_routes(self):
        for label in s.PANEL:
            req=parse_qs(s.search(label).split("?",1)[1])
            self.assertEqual(req["resultType"],["idlist"])
            self.assertEqual(req["pageSize"],["1"])
            term=req["query"][0]
            self.assertTrue(term.startswith(s.BASE+' AND PUB_YEAR:2026 AND '))
            self.assertIn('PUB_TYPE:"Review"',term)
            if label=="residual":
                self.assertIn(s.TOPIC,term)
                with self.assertRaises(ValueError):
                    s.search(label,"*")
            else:
                self.assertIn(s.DATE,term)
                self.assertTrue(term.endswith(" AND NOT "+s.PROTEIN))
                self.assertIn(s.OMICS,term)
                self.assertEqual(s.CLASSES in term,label=="classes")
                self.assertEqual(" AND NOT "+s.OMICS in term,label=="classes")

    def test_counts(self):
        sample=dict(request=dict(queryString=s.query("classes"),resultType="idlist"),
                    hitCount=10,resultList=dict(result=[{}]))
        self.assertEqual(s.count(s.pack(sample),"classes"),10)
        with self.assertRaises(ValueError):
            s.count(s.pack(sample),"proteomics")
        for patch in (dict(hitCount=True),dict(resultList={}),dict(errorMessage="warning")):
            with self.assertRaises(ValueError):
                s.count(s.pack(sample|patch),"classes")

    def test_bounds(self):
        self.assertEqual(s.follow(dict(residual=1,classes=0,proteomics=3000)),["proteomics"])
        self.assertEqual(s.follow(dict(residual=1,classes=3001,proteomics=0)),[])
        with self.assertRaises(ValueError):
            s.follow(dict(residual=1,classes=-1,proteomics=1))
