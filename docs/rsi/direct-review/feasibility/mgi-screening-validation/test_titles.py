"""Offline fixtures. No requests or corpus access."""
import unittest

from title_audit import classify
from title_history import key, projection


class Fixtures(unittest.TestCase):
    def test_combined_aliases(self):
        records = {"train":["1","2","3","4"],"test":["5","6","7"]}
        titles = {"1":"Name example!","2":"NＡME-EXAMPLE", "3":"   ",
                  "5":"Name EXAMPLE", "6":"Other", "7":"Former"}
        history = [("fixed_prior",{key("name example")}),
                   ("earlier",{key("name example"),key("former")})]
        output = classify(records,titles,history)
        for p in ("1","2"):
            self.assertEqual(output[p]["reasons"],["prior_title","within_year","across_years"])
            self.assertEqual(output[p]["prior_sources"],["fixed_prior","earlier"])
            self.assertEqual(output[p]["first_id"],"1")
        self.assertEqual(output["5"]["reasons"],["prior_title","across_years"])
        self.assertEqual(output["3"]["reasons"],["empty_title"])
        self.assertEqual(output["4"]["reasons"],["not_returned"])
        self.assertEqual(output["6"]["reasons"],[])
        self.assertEqual(output["7"]["reasons"],["prior_title"])

    def test_bad_inputs(self):
        with self.assertRaises(ValueError):
            classify({"a":["1"],"b":["1"]},{},[])
        with self.assertRaises(ValueError):
            classify({"a":["1"]},{"2":"unexpected"},[])

    def test_dedicated_fields_only(self):
        raw = b'[{"title":"Test \\"x\\" \\u0061","x":"quoted \\"title\\": \\"other\\""}, {"title":null}]'
        self.assertEqual(list(projection(raw)),['Test "x" a',""])


if __name__=="__main__":
    unittest.main()
