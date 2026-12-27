"""Isolate classification from identification in synthetic checks."""
import unittest
from unittest.mock import patch
import union_roles as u
from collections import Counter

class GateTests(unittest.TestCase):
    def test_counts(self):
        self.assertEqual(u.excluded_code({"additional":259460,"included":93333,"excluded":191364}),"additional")
        self.assertEqual(u.excluded_code({"1.0":259460,"0":93333,"2":191364}),"1.0")
    def test_discrepancy(self):
        for d in ({"a":0},{"included":259460,"excluded":191364,"additional":93333},
                  {"":259460,"0":93333,"2":191364},{"1":259459,"0":93333,"2":191364},
                  {"1":259460,"0":93333,"2":191364,"3":1}):
            with self.assertRaises(u.Discrepancy):
                u.excluded_code(d)
    def test_polarity(self):
        def data(c):
            return [[None,"x","anonymous",None,None,None,"candidate"+str(i),None,r] for i,r in enumerate(c)]
        for labels in ("012","021"):
            with patch.object(u,"require_inputs"),patch.object(u,"excluded_code",return_value="0"),patch.object(u,"source",return_value=data(labels)):
                self.assertEqual([k[-1] for k in u.pairs()],["","candidate1","candidate2"])
    def test_earlier(self):
        self.assertEqual(len(u.historical()),90)
    def test_prior_identity(self):
        with patch.object(u,"old",return_value={"cd123456"}):
            with self.assertRaises(ValueError):u.historical()

if __name__=="__main__":
    unittest.main()
