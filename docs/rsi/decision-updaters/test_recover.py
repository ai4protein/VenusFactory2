"""Synthetic parent and child receipt chains. No acquisition or disk I/O."""

from copy import deepcopy
from datetime import date, timedelta
from hashlib import sha256
import json
import unittest
from unittest.mock import Mock, patch

import multiple
import recover


def _hash(s):
    return sha256(s.encode("ascii")).hexdigest()


def _url(span):
    return "mock/" + "/".join(map(str, span))


def _span(n):
    day = date(2009, 1, n)
    return day, day + timedelta(3), date(2009, 1, 1), date(2010, 12, 31)


def _pair(n, request, count, **link):
    common = dict(page=n, state="ok", request=request, total=count)
    return [dict(common, stage="request", http=200, attempt=1, response=_hash("raw/" + request)),
            dict(common, stage="slice", digest=_hash("slice/" + request), **link)]


def _recovery(page, ordinal, source, counts):
    span, prior = source
    events = [dict(stage="request", state="failed", attempt=i, page=page,
                   request=prior["request"], http=503, retry=2**i if i < 4 else None,
                   kind="ValueError", lines=[]) for i in range(1, 5)]
    events.append(dict(stage="stopped", state="failed", kind="RuntimeError", lines=[]))
    a, b, c, d = span
    halves = ((a, a + timedelta(1), c, d), (b - timedelta(1), b, c, d))
    children = []
    for pos, (child, size) in enumerate(zip(halves, counts, strict=True)):
        children.extend(_pair(2 * ordinal - 1 + pos, _hash(_url(child)), size, parent=page))
    events.append(dict(stage="assembled", state="ok", page=page, previous=prior["page"],
                       request=prior["request"], total=prior["total"], ordinal=ordinal,
                       digest=_hash(f"joined/{page}"), parts=[r["digest"] for r in children[1::2]]))
    return events, children


class RecoveryTest(unittest.TestCase):
    def setUp(self):
        self.leaves = [(_span(n), dict(page=i, request=_hash(_url(_span(n))), total=count))
                       for n, i, count in ((1, 2, 3), (5, 4, 2), (9, 7, 1))]
        self.enterContext(patch.object(multiple, "leaves", return_value=self.leaves))
        self.enterContext(patch.object(recover.base, "url", _url))
        self.enterContext(patch.object(recover.base, "build_opener", side_effect=AssertionError))
        self.child_file = Mock()
        self.enterContext(patch.object(recover, "CHILDREN", self.child_file))
        self.first, left = _recovery(1, 1, self.leaves[0], (2, 1))
        self.middle = _pair(2, self.leaves[1][1]["request"], 2, previous=4)
        self.last, right = _recovery(3, 2, self.leaves[2], (0, 1))
        self.parents = self.first + self.middle + self.last
        self.children = left + right

    def replay(self, parents, children=None):
        rows = self.children if children is None else children
        self.child_file.read_bytes.return_value = b"".join(
            json.dumps(r).encode() + b"\n" for r in rows)
        return multiple.receipts(parents)

    def test_regular_and_recovered_order_with_empty_half(self):
        recover.receipt(self.first[-1], self.children[:4])
        recover.receipt(self.last[-1], self.children)
        expected = [self.first[-1], self.middle[-1], self.last[-1]]
        self.assertEqual(self.replay(self.parents), expected)
        self.assertEqual(self.replay(self.first + self.middle, self.children[:4]), expected[:2])
        self.assertEqual(self.replay(self.first[:-1], []), [])

    def test_regular_without_child_ledger(self):
        log = []
        for i, (_, prior) in enumerate(self.leaves, 1):
            log.extend(_pair(i, prior["request"], prior["total"], previous=prior["page"]))
        self.assertEqual(multiple.receipts(log), log[1::2])
        self.child_file.read_bytes.assert_not_called()

    def test_child_tamper(self):
        for n, key, val in ((0, "http", 503), (1, "digest", _hash("other")),
                            (1, "parent", 2), (3, "state", "failed"), (5, "total", 1)):
            rows = deepcopy(self.children)
            rows[n][key] = val
            with self.subTest(n=n, key=key), self.assertRaises(ValueError):
                self.replay(self.parents, rows)
        # Tamper both records so simple request/slice equality still succeeds.
        for n, key, value in ((0, "request", _hash("different span")), (0, "page", 7),
                              (4, "page", 1), (2, "total", 2)):
            rows = deepcopy(self.children)
            rows[n][key] = rows[n + 1][key] = value
            with self.subTest(n=n, key=key), self.assertRaises(ValueError):
                self.replay(self.parents, rows)
        for rows in (self.children[:-1], self.children[:-2],
                     self.children[2:4] + self.children[:2] + self.children[4:]):
            with self.assertRaises(ValueError):
                self.replay(self.parents, rows)

    def test_parent_binding_and_sequence(self):
        for key, value in (("state", "failed"), ("request", _hash("wrong")), ("previous", 1),
                           ("total", 4), ("ordinal", 0), ("ordinal", 2),
                           ("parts", self.first[-1]["parts"][::-1])):
            rows = deepcopy(self.parents)
            rows[5][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.replay(rows)
        for bad in (self.middle + self.first, self.first + self.last,
                    self.first + self.first, self.middle[:1] + self.first + self.middle[1:],
                    self.first + self.middle[:1], self.last + self.middle + self.first):
            with self.assertRaises(ValueError):
                self.replay(bad)

    def test_recovery_requires_matching_failed_requests(self):
        for bad in (self.first[1:], self.first[:-2] + self.first[-1:], self.first[-1:]):
            with self.assertRaises(ValueError):
                self.replay(bad, self.children[:4])
        for key, value in (("page", 2), ("attempt", 1), ("request", _hash("other")),
                           ("http", 404), ("http", 200)):
            events = deepcopy(self.first)
            events[2][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.replay(events, self.children[:4])

    def test_ordinals_are_in_parent_order_even_if_links_match(self):
        # Individually consistent child pairs are insufficient if the two
        # assemblies have been assigned reversed ordinals.
        first, later = _recovery(1, 2, self.leaves[0], (2, 1))
        last, earlier = _recovery(3, 1, self.leaves[2], (0, 1))
        children = earlier + later
        recover.receipt(first[-1], children)
        recover.receipt(last[-1], children)
        with self.assertRaises(ValueError):
            self.replay(first + self.middle + last, children)


if __name__ == "__main__":
    unittest.main()
