"""Synthetic bibliographic response and immutable acquisition checks."""
from datetime import date
import unittest

import handoff_population as pop


class Counts(unittest.TestCase):
    def test_years_and_filter(self):
        self.assertEqual(pop.YEARS, tuple(range(2018, 2025)))
        term = pop.expression(date(2022, 1, 1), date(2022, 2, 1))
        self.assertIn('ABSTRACT:"protein"', term)
        self.assertIn('ABSTRACT:"proteins"', term)
        self.assertIn("AND NOT (TITLE:", term)
        self.assertEqual(term.count("TITLE:"), 6)
        for ends in ((2017, 2017), (2023, 2024), (2025, 2025)):
            with self.assertRaises(ValueError):
                pop.expression(*(date(v, 1, 1) for v in ends))

    def test_counts(self):
        def response(n):
            return pop.pack(dict(hitCount=n, request={"queryString": "query"}))

        self.assertEqual(pop.size(response(0), "query"), 0)
        self.assertEqual(pop.size(response(1200), "query"), 1200)
        for n in (True, "1200", -1, 1.5):
            with self.assertRaises(ValueError):
                pop.size(response(n), "query")
        with self.assertRaises(ValueError):
            pop.size(response(9), "other")

    def test_ledger_including_retries_and_interruption(self):
        def event(i, op, **kw):
            return dict(query="local", attempt=i, event=op, **kw)
        seq = [event(1, "start"), event(1, "interrupted"), event(2, "start"),
               event(2, "failed", status=503), event(3, "start"), event(3, "ok", digest="x")]
        expected = [("local", "x")]
        pop.verify_requests(seq, expected)
        for wrong in [seq[:-1], seq + seq, seq[2:], [*seq[:3], event(2, "failed", status=429), *seq[4:]]]:
            with self.assertRaises(ValueError):
                pop.verify_requests(wrong, expected)
        with self.assertRaises(ValueError):
            pop.verify_requests(seq, [("local", "other")])


if __name__ == "__main__":
    unittest.main()
