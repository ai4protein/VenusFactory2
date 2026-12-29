import unittest
from datetime import date
from unittest.mock import patch
import json

from acquire import hashed, sample, traverse, validate
from frame import WINDOWS


class Intake(unittest.TestCase):
    def test_spans_and_split(self):
        seen = []
        def read(w, span, page):
            seen.append([w, span, page])
            return [None, 1001, 500, 501, 0, 1, 2, 3][page-1]
        dates = [(date(2011, 1, 1), date(2011, 12, 31))]
        self.assertEqual(traverse(read, dates, [1007]), 8)
        self.assertEqual(seen[2][1][0], dates[0][0])
        self.assertEqual(seen[4][1][1], date(2011, 3, 31))
        self.assertEqual(seen[-1][1][1], dates[0][1])
        with self.assertRaises(ValueError):
            traverse(read, dates, [1006])
        with self.assertRaises(ValueError):
            traverse(lambda w, s, i: 1100 if i == 1 else 1, dates, [5])

    def test_shape(self):
        with self.assertRaises(ValueError):
            sample.parse(json.dumps(dict(hitCount=1, resultList={})), WINDOWS[0])
        with self.assertRaises(ValueError):
            validate([])
        with self.assertRaises(ValueError):
            validate([dict(stage="request", page=1, state="ok", attempt=1)], False)

    def test_wrong_window_and_request(self):
        rows = []
        def read(w, span, page):
            meta = dict(page=page, state="ok", total=0, request=hashed(sample.url(span)))
            rows.append(dict(meta, stage="request", attempt=1, http=200, length=5))
            rows.append(dict(meta, stage="slice", window=w))
            return 0
        totals = [0, 0]
        n = traverse(read, WINDOWS, totals)
        self.assertEqual(n, 100)
        rows.append(dict(stage="complete", state="ok", totals=totals, slices=n))
        with patch("acquire.counts", return_value=totals):
            self.assertEqual(len(validate(rows)), n)
            rows[1]["window"] = 1
            with self.assertRaises(ValueError):
                validate(rows)
            rows[1]["window"] = 0
            rows[0]["request"] = rows[1]["request"] = "changed"
            with self.assertRaises(ValueError):
                validate(rows)
