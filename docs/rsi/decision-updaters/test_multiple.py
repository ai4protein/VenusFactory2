"""Synthetic checks for per-leaf equality and conservative ISSN resolution."""

from datetime import date
from hashlib import sha256
import json
import unittest
from unittest.mock import patch

import multiple


SPAN = (date(2009, 1, 1), date(2009, 1, 5), date(2009, 1, 1), date(2010, 12, 31))


def digest(text):
    return sha256(text.encode("ascii")).hexdigest()


def journal(key):
    return digest("adapt-issn/" + key)


def serial(remainder):
    return next(f"{n:08d}" for n in range(1, 10000)
                if int(journal(f"{n:08d}"), 16) % 8 == remainder)


def article(n, issn, **updates):
    number = str(887654320 + n)
    return dict(id=number, pmid=number, source="MED", journalIssn=issn,
                title=f"Imaginary document {n}", pmcid=f"PMC99999{n}",
                doi=f"10.5555/mock-{n}", firstPublicationDate="2009-01-01",
                firstIndexDate="2010-01-01", isOpenAccess="N", hasLabsLinks="Y",
                hasDbCrossReferences="N", hasReferences="Y") | updates


def raw(items):
    return json.dumps(dict(hitCount=len(items), resultList=dict(result=items))).encode()


class MultipleTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(multiple.base, "project", return_value=([7, 8], [91])))

    def test_semicolons_and_duplicates(self):
        self.assertEqual(multiple.identifiers(" 1234-567X; ;0000-1112;1234567x; "),
                         ["00001112", "1234567x"])
        self.assertEqual(multiple.identifiers("1234-567X;1234567x"), ["1234567x"])
        for text in ("", " ; ; ", "1234-567X;bad", "0000-1234;1234-567Y",
                     "0123-4567;123", "1234-5678,2345-6789", "1234;5678"):
            with self.subTest(text=text):
                self.assertEqual(multiple.identifiers(text), [])
                _, keys, payload = multiple.project(article(1, text), SPAN)
                self.assertEqual(keys, [])
                self.assertIsNone(payload)

    def test_payload_follows_corrected_partition(self):
        items = [article(k, f"9000000{k};{serial(k)};{serial(k)}") for k in range(8)]
        block = multiple.parse(raw(items), SPAN)
        clean, conflicts = multiple.resolve(block["rows"])
        self.assertEqual(conflicts, 0)
        fit, dev = multiple.base.assign([row for row, _ in clean])
        self.assertEqual(fit, [digest(items[0]["id"])])
        self.assertEqual(dev, {journal(serial(k)): [digest(items[k]["id"])] for k in range(1, 5)})
        for k, ((old, keys, _), (row, payload)) in enumerate(zip(block["rows"], clean)):
            self.assertEqual(old["j"], "")
            self.assertEqual(keys, [journal(serial(k)), journal(f"9000000{k}")])
            self.assertEqual(row["j"], keys[0])
            if k == 0:
                self.assertEqual(payload, [[7, 8], [1, 0, 1]])
            elif k <= 4:
                self.assertEqual(payload, [[7, 8], [1, 0]])
                altered = items[k] | {"hasReferences": "N"}
                self.assertEqual(multiple.project(altered, SPAN), block["rows"][k])
            else:
                self.assertIsNone(payload)

    def test_alias_conflict_discards_every_canonical_member(self):
        a, b, c, shared = serial(0), serial(1), serial(4), "9999999x"
        records = [article(1, a), article(2, f"{shared};{a}"),
                   article(3, f"{b};{shared}", isOpenAccess="Y"), article(4, b),
                   article(5, shared), article(6, c), article(7, f"{c};{c}")]
        data = multiple.parse(raw(records), SPAN)["rows"]
        clean, conflicts = multiple.resolve(data)
        self.assertEqual(conflicts, 3)
        self.assertEqual([r["ok"] for r, _ in clean], [False] * 5 + [True] * 2)
        self.assertTrue(all(payload is None for _, payload in clean[:5]))
        self.assertEqual(multiple.base.assign([r for r, _ in clean]),
                         ([], {journal(c): sorted([digest(records[n]["id"]) for n in (5, 6)],
                                                 key=lambda i: digest("adapt-time/" + i))}))
        backwards, count = multiple.resolve(data[::-1])
        self.assertEqual((clean, conflicts), (backwards[::-1], count))

    def test_old_membership_is_a_multiset_per_leaf(self):
        a, b = article(1, serial(0)), article(2, serial(1))
        initial = multiple.base.parse(raw([a, a, b]), SPAN)
        self.assertIsNone(multiple.verify(initial, multiple.parse(raw([b, a, a]), SPAN)))
        changed = [b, a | {"id": "887654329", "pmid": "887654329"},
                   a | {"journalIssn": serial(2)}, a | {"doi": "10.5555/changed"},
                   a | {"pmcid": "PMC999990"}, a | {"title": "Another article"},
                   a | {"firstIndexDate": "2010-05-02"}, a | {"isOpenAccess": "Y"}]
        for replacement in changed:
            with self.assertRaises(ValueError):
                multiple.verify(initial, multiple.parse(raw([b, a, replacement]), SPAN))
        with self.assertRaises(ValueError):
            multiple.verify(initial, multiple.parse(raw([a, b]), SPAN))
        # A swap across leaves preserves global membership but fails both checks.
        for left, right in ((a, b), (b, a)):
            with self.assertRaises(ValueError):
                multiple.verify(multiple.base.parse(raw([left]), SPAN),
                                multiple.parse(raw([right]), SPAN))

    def test_limits_of_old_identifier_projection(self):
        # The old digest can only bind fields that survived the first parser.
        a = article(1, f"{serial(0)};90000001")
        b = a | {"journalIssn": f"{serial(1)};90000002"}
        first, second = (multiple.project(v, SPAN) for v in (a, b))
        self.assertEqual(first[0], second[0])
        self.assertNotEqual(first[1], second[1])

    def test_empty_leaf_and_invalid_responses(self):
        empty = multiple.parse(raw([]), SPAN)
        self.assertEqual(empty, {"rows": [], "total": 0})
        multiple.verify(empty, empty)
        for response in (b'{"error":"failed"}', b'{"hitCount":1,"resultList":{}}',
                         b'{"hitCount":false,"resultList":{}}',
                         raw([article(1, serial(0), pmid="invalid")])):
            with self.assertRaises(ValueError):
                multiple.parse(response, SPAN)
        with patch.object(multiple.base, "SIZE", 1), self.assertRaises(ValueError):
            multiple.parse(raw([article(1, serial(0)), article(2, serial(1))]), SPAN)


if __name__ == "__main__":
    unittest.main()
