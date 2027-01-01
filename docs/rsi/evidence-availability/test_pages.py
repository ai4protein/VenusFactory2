from datetime import date, timedelta
import json
from unittest import TestCase
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

import pages as p


def simulate(data, limit=5):
    terms = p.term(*next(p.intervals()))
    history = []

    def reply(name, uri):
        count, cursor, next_one, entries = data[len(history)]
        params = parse_qs(urlsplit(uri).query)
        if params["cursorMark"] != [cursor] or params["query"] != [terms]:
            raise ValueError("query sent")
        report = dict(hitCount=count, request=dict(queryString=terms, resultType="lite", pageSize=2),
                      resultList=dict(result=[dict(id=str(k), source="MED") for k in entries]))
        if next_one is not None:
            report["nextCursorMark"] = next_one
        return json.dumps(report).encode()

    with patch.object(p, "WIDTH", 2):
        pages = list(p.count_pages(0, terms, reply, history, limit))
    return pages, history


class Pagination(TestCase):
    def test_intervals(self):
        expected = date(2023, 1, 1)
        for start, end in p.intervals():
            self.assertEqual(date.fromisoformat(start), expected)
            self.assertGreaterEqual(end, start)
            expected = date.fromisoformat(end) + timedelta(days=1)
        self.assertEqual(expected, date(2026, 1, 1))

    def test_short_and_complete(self):
        for n, data in ((0, [(0, "*", None, [])]), (2, [(2, "*", "unused", [1, 2])]),
                        (3, [(3, "*", "A++=", [1, 2]), (3, "A++=", None, [3])])):
            pages, history = simulate(data)
            self.assertEqual(sum(map(len, pages)), n)
            self.assertEqual(len(data), len(history))

    def test_reject_malformed(self):
        for data in ([(3, "*", "*", [1, 2])], [(3, "*", None, [1, 2])], [(3, "*", "next", [1])],
                     [(3, "*", "b", [1, 2]), (4, "b", "unused", [3, 4])],
                     [(13, "*", "b", [1, 2])], [(1, "*", None, [1, 2])]):
            with self.assertRaises(ValueError):
                simulate(data)
        with self.assertRaises(ValueError):
            simulate([(3, "*", "c", [1, 2])], 1)
