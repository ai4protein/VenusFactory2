import json
from unittest import TestCase
from urllib.parse import parse_qs, urlparse

import availability as a


class Capacity(TestCase):
    def test_limit_and_year(self):
        for year in a.YEARS:
            target = urlparse(a.address(a.span(year), 1))
            self.assertEqual(target.hostname, "www.ebi.ac.uk")
            self.assertEqual(target.scheme, "https")
            query = parse_qs(target.query)
            self.assertEqual(query["resultType"], ["lite"])
            self.assertEqual(query["pageSize"], ["1"])
            self.assertIn(f"[{year}-01-01 TO {year}-12-31]", query["query"][0])
        with self.assertRaises(ValueError):
            a.span(2022)

    def test_reject_redirect_or_extra_fields(self):
        with self.assertRaises(ValueError):
            a.address("https://example.invalid", 1)
        with self.assertRaises(ValueError):
            a.address(a.span(2024), 0)
        with self.assertRaises(ValueError):
            a.address(a.span(2024), 1, "next\n")
        term = a.span(2025)
        row = {"id": "12345", "source": "MED"}
        trials = dict(hitCount=9, request=dict(queryString=term, resultType="lite", pageSize=1),
                      resultList={"result": [row]})
        self.assertEqual(a.validate(json.dumps(trials), term, 1), (9, [row], None))
        for key, value in (("source", "PMC"), ("id", "-1"), ("abstractText", "hidden")):
            trials["resultList"]["result"] = [dict(row, **{key: value})]
            with self.assertRaises(ValueError):
                a.validate(json.dumps(trials), term, 1)
        with self.assertRaises(ValueError):
            a.validate('{"hitCount":2,"hitCount":3}', term, 1)

    def test_no_outcome_value_in_probe(self):
        term = a.span(2023)
        for change in ("Y", "N"):
            row = dict(id="23456", source="MED", hasSuppl=change)
            trial = dict(hitCount=120, request=dict(queryString=term, resultType="lite", pageSize=1),
                         resultList={"result": [row]})
            n, rows, _ = a.validate(json.dumps(trial), term, 1)
            self.assertEqual(n, 120)
            self.assertEqual(type(rows[0]["hasSuppl"]).__name__, "str")
