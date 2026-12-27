"""Invented paired projections and receipts. No files or service calls."""
from copy import deepcopy
from hashlib import sha256
import json
from unittest import TestCase

import protection as p


def sha(blob):
    return sha256(blob).hexdigest()


def pack(obj):
    return (json.dumps(obj, separators=(",", ":"), sort_keys=True)+"\n").encode()


def covered(number, items):
    ordered = sorted(items, key=lambda i: (sha(f"seed-split-v1/{number}/{i}".encode()), i))
    n = len(items)//2
    row = dict(number=number, year=2014, title="a"*64, doi=None, status="covered",
               seeds=sorted(ordered[:n]))
    return row, sorted(ordered[n:])


def receipt(ids, shown, sealed, missing):
    url = ("https://icite.od.nih.gov/api/pubs?pmids="+",".join(map(str, ids))+
           "&legacy=false&fl=pmid,pubYear,title,doi,citedPmids")
    return dict(plan=p.PLAN, request=sha(url.encode()), year=2014, count=len(ids),
                attempt=2, utc="2025-01-02T03:04:05+00:00", response="c"*64, size=4096,
                status=200, shown=sha(shown), protected=sha(sealed), missing=missing,
                duplicates=1, self_links=1)


class Protection(TestCase):
    def setUp(self):
        self.ids = [42, 41, 44, 43, 45, 46, 47, 48, 49]
        self.rows = []
        self.sealed = dict(nonce="f"*64, hold=[])
        for number, refs in zip(self.ids[:4], ([1, 2, 3, 4, 5], [1, 2, 3, 4], [], [2]),
                                strict=True):
            row, held = covered(number, refs)
            self.rows.append(row)
            self.sealed["hold"].append(held)
        base = dict(seeds=None, title="a"*64, year=2014, doi="b"*64)
        self.rows.extend([
            dict(number=45, status="absent", seeds=None),
            dict(base, number=46, status="unknown_year", year=None),
            dict(base, number=47, status="different_year", year=2015),
            dict(base, number=48, status="missing_title", title=None),
            dict(base, number=49, status="unknown_links"),
        ])
        self.sealed["hold"].extend([None]*5)
        self.mask = {90}, frozenset({sha(b"91")})
        self.seen = {"d"*64}

    def args(self, *, rows=None, sealed=None, ids=None, mask=None):
        shown = pack(self.rows if rows is None else rows)
        hidden = pack(self.sealed if sealed is None else sealed)
        ids = self.ids if ids is None else ids
        return [shown, hidden, receipt(ids, shown, hidden, 1), ids,
                self.mask if mask is None else mask, self.seen]

    def rejected(self, args):
        before = self.seen.copy()
        with self.assertRaises(ValueError):
            p.verify(*args)
        self.assertEqual(self.seen, before)

    def test_empty_odd_even_missing_and_nonce(self):
        args = self.args()
        answer = p.verify(*args)
        self.assertEqual(list(answer), self.ids)
        for number, held in zip(self.ids, self.sealed["hold"], strict=True):
            if held is None:
                self.assertIsNone(answer[number])
            else:
                self.assertIs(type(answer[number]), frozenset)
                self.assertEqual(answer[number], set(held))
        self.assertEqual([len(answer[i]) for i in self.ids[:4]], [3, 2, 0, 1])
        self.assertEqual(self.seen, {"d"*64, "f"*64})
        self.rejected(args)
        self.rejected(self.args(sealed=dict(self.sealed, nonce="d"*64)))

    def test_full_batch(self):
        ids = list(range(1001, 1151))
        pairs = [covered(i, range(1, (i % 27)+1)) for i in ids]
        shown = pack([r for r, _ in pairs])
        hidden = pack(dict(nonce="1"*64, hold=[h for _, h in pairs]))
        r = receipt(ids, shown, hidden, 0)
        expected = {i: frozenset(h) for i, (_, h) in zip(ids, pairs, strict=True)}
        self.assertEqual(p.verify(shown, hidden, r, ids, self.mask, self.seen), expected)

    def test_success_receipt(self):
        for field, value in (
            ("plan", "c"*64), ("request", "b"*64), ("count", 8), ("count", 9.0),
            ("status", 429), ("status", 200.0), ("attempt", 0), ("attempt", 5),
            ("attempt", True), ("utc", "invalid"), ("utc", "2025-01-02T03:04:05"),
            ("response", "x"*64), ("size", 16777217), ("size", False),
            ("year", 2012), ("year", 2022), ("year", 2014.0), ("missing", 0),
            ("missing", True), ("self_links", 9), ("duplicates", -1),
            ("shown", "e"*64), ("protected", "b"*64), ("failure", "OSError"),
        ):
            args = self.args()
            args[2][field] = value
            with self.subTest(field=field, value=value):
                self.rejected(args)
        for field in self.args()[2]:
            args = self.args()
            del args[2][field]
            self.rejected(args)

    def test_canonical_bytes_and_schema(self):
        for i, field in enumerate(("shown", "protected")):
            blob = self.args()[i]
            for bad in (blob+b" ", blob[:-1], b"null\n", b"\xff", b"["*3500+b"0"+b"]"*3500):
                args = self.args()
                args[i] = bad
                args[2][field] = sha(bad)
                self.rejected(args)
        args = self.args()
        args[1] = b'{"nonce":"extra",'+args[1][1:]
        args[2]["protected"] = sha(args[1])
        self.rejected(args)
        for nonce in (None, True, 10, "", "a"*63, "A"*64, "0"*65, "f"*63+"g"):
            self.rejected(self.args(sealed=dict(self.sealed, nonce=nonce)))
        self.rejected(self.args(sealed=dict(self.sealed, extra=0)))
        self.rejected(self.args(sealed=dict(self.sealed, hold=self.sealed["hold"][:-1])))
        self.rejected(self.args(rows=self.rows[:-1]))

    def test_order_coverage_and_bindings(self):
        for ids in ([], [True], [0], [10**10], [1, 1], [None], list(range(1, 152)),
                    self.ids[::-1], [41]+self.ids[1:]):
            self.rejected(self.args(ids=ids))
        self.rejected(self.args(rows=self.rows[::-1]))
        for index, fields in (
            (0, dict(number=42.0)), (0, dict(year=2014.0)), (0, dict(title=None)),
            (0, dict(title="title")), (0, dict(doi=77)), (0, dict(title="A"*64)),
            (0, dict(number=41)), (0, dict(extra=1)), (0, dict(status="other")),
            (4, dict(title=None)), (4, dict(seeds=[])), (5, dict(year=2014)),
            (6, dict(year=2014)), (7, dict(title="c"*64)), (8, dict(year=None)),
        ):
            rows = self.rows.copy()
            rows[index] = dict(rows[index], **fields)
            self.rejected(self.args(rows=rows))
        for mask in (([90], set()), ({"90"}, set()), (set(), {"91"})):
            self.rejected(self.args(mask=mask))

    def test_recommitted_disallowed_references(self):
        # Each modified single item would otherwise have a valid split.
        for bad in (0, -1, True, 2.0, "2", [], 10**10, 43, 44, 90, 91):
            sealed = deepcopy(self.sealed)
            sealed["hold"][3] = [bad]
            self.rejected(self.args(sealed=sealed))
        for bad in (90, 91, 42):
            rows = self.rows.copy()
            rows[0] = dict(rows[0], seeds=[rows[0]["seeds"][0], bad])
            self.rejected(self.args(rows=rows))

    def test_resigned_split_tampering(self):
        first = self.rows[0]["seeds"]
        held = self.sealed["hold"][0]
        for bad in (None, first[::-1], [first[0]]*2, [held[0], first[1]]):
            rows = self.rows.copy()
            rows[0] = dict(rows[0], seeds=bad)
            self.rejected(self.args(rows=rows))
        for index, bad in ((0, None), (0, held[::-1]), (0, [held[0]]+held),
                           (0, sorted(held+[first[0]])), (4, []), (8, [])):
            sealed = deepcopy(self.sealed)
            sealed["hold"][index] = bad
            self.rejected(self.args(sealed=sealed))
        # Preserve union, disjointness and ordering but break split priority or parity.
        for seeds in (sorted([first[0], held[0]]), sorted(first+[held[0]])):
            rows, sealed = deepcopy((self.rows, self.sealed))
            rows[0]["seeds"] = seeds
            sealed["hold"][0] = sorted(set(first+held)-set(seeds))
            self.rejected(self.args(rows=rows, sealed=sealed))
        self.assertEqual(len(p.verify(*self.args())), 9)
