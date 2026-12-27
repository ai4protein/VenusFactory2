"""Only synthetic token aliases and independent query/document pseudonyms."""
from copy import deepcopy
from math import log, sqrt
import unittest

import narrow
from rank import Index, WINDOW
from reader import digest


def word(s):
    return digest("record-link/v1/"+s)[:24]


P, PS = word("protein"), word("proteins")


def pair(name, query, tokens, asof="2019-01-01", available=None):
    return dict(q="q"+name, doc="d"+name, journal="v"+name, year=int(asof[:4]),
                query=list(query), tokens=list(tokens), literal=bool({P, PS} & set(query)),
                asof=asof, available=available or asof)


class Narrow(unittest.TestCase):
    def test_absence_abstention_missed_and_inclusive_date(self):
        rows = [
            pair("late", ("x", "a"), (P, "z"), "2021-02-04"),
            pair("empty", ("x",), ("x",), "2019-03-01"),
            pair("present", ("absent",), (PS, "a"), "2020-01-01"),
            pair("hit", (P, "x"), (P, "x"), "2020-03-02"),
            pair("filtered", ("x",), ("x", "a"), "2020-03-02"),
        ]
        original = deepcopy(rows)
        out = narrow.build(rows)
        self.assertEqual(rows, original)
        self.assertEqual(out, narrow.build(reversed(rows))[::-1])
        self.assertEqual([x["q"] for x in out], [r["q"] for r in rows])
        self.assertEqual([(x["available"], x["nonempty"], x["correct"]) for x in out],
                         [(True, True, False), (False, False, False), (True, False, False),
                          (True, True, True), (False, True, False)])
        for source, record in zip(rows, out, strict=True):
            self.assertEqual(set(record), {"q", "journal", "year", "literal", "available",
                                           "nonempty", "correct", "features"})
            for key in ("journal", "year", "literal"):
                self.assertEqual(record[key], source[key])
            for key in ("available", "nonempty", "correct", "literal"):
                self.assertIs(type(record[key]), bool)
            if record["nonempty"]:
                self.assertEqual(len(record["features"]), 10)
                self.assertTrue(all(type(f) is float and 0 <= f <= 1 for f in record["features"]))
            else:
                self.assertIsNone(record["features"])

    def test_needle_in_query_does_not_admit_ppr(self):
        row = pair("zero", (PS, "x"), ("x", word("proteinaceous")))
        self.assertEqual(narrow.build([row]), [
            dict(q="qzero", journal="vzero", year=2019, literal=True,
                 available=False, nonempty=False, correct=False, features=None)
        ])

    def test_singleton_exact_and_repetition(self):
        for p in (P, PS):
            exact = pair("a", (p, "a"), (p, "a"))
            x = narrow.build([exact])[0]
            self.assertTrue(x["correct"])
            for f in x["features"]:
                self.assertAlmostEqual(f, 1.0)
            repeated = pair("b", (p, "a", "a", "b"), (p, "a", "a", "a", "b"))
            values = narrow.build([repeated])[0]["features"]
            expected = [1., 0., 8/sqrt(66), 4/sqrt(18), .8, .8, .8, .8, .8, 1.]
            for f, wanted in zip(values, expected, strict=True):
                self.assertAlmostEqual(f, wanted)

    def test_full_restricted_bank_statistics_before_eligibility(self):
        # Only the first item is eligible. The future literal item affects IDF.
        early = pair("e", (P, "b"), (P, "a"))
        future = pair("f", (P, "b"), (P, "b"), "2021-01-01")
        excluded = pair("z", ("a",), ("a",), "2020-02-01")
        x = narrow.build([early, future, excluded])[0]["features"]
        self.assertEqual(x, narrow.build([early, future])[0]["features"])
        self.assertNotEqual(x, narrow.build([early])[0]["features"])
        self.assertAlmostEqual(x[2], 1/(1+(1+log(3/2))**2))
        self.assertEqual(x[3], 0.0)
        self.assertEqual(x[4], .5)
        self.assertAlmostEqual(x[5], 3/5)
        self.assertEqual(x[5], x[6])
        self.assertEqual(x[7:], [.6, 1., 1/3])

    def test_tie_break_and_counterpart_never_affect_features(self):
        # The first token and query are identical. Ambiguous exact match abstains.
        rows = [pair(name, (P, "a"), (P, "a")) for name in ("b", "a")]
        b, a = narrow.build(rows)
        self.assertFalse(b["correct"])
        self.assertTrue(a["correct"])
        self.assertEqual(a["features"], b["features"])
        self.assertEqual(a["features"][1], 1.0)
        self.assertAlmostEqual(a["features"][5], .8)
        self.assertAlmostEqual(a["features"][6], (4/61-4/62)/(5/61))
        self.assertEqual(a["features"][7], .8)
        rows[0]["doc"], rows[1]["doc"] = rows[1]["doc"], rows[0]["doc"]
        changed = narrow.build(rows)
        self.assertTrue(changed[0]["correct"])
        self.assertFalse(changed[1]["correct"])
        self.assertEqual(changed[0]["features"], b["features"])

    def test_winner_outside_bigram_window_still_gets_positive_cosine(self):
        query = (P, *"abcdefghijk")
        rows = [pair("t", query, (P, *"acbedgfihkj"))]
        for i in range(40):
            rows.append(pair(f"x{i}", (), (P, *"abc", str(i))))
            rows.append(pair(f"y{i}", ("y",), (*"ihgfedcba", P, str(i))))
        docs = {r["doc"]: tuple(r["tokens"]) for r in rows}
        ranks = Index(docs).top(query, set(docs), k=len(rows))
        winner, score = ranks["rrf"][0]
        self.assertEqual(winner, "dt")
        self.assertNotIn(winner, dict(ranks["bigram"][:WINDOW]))
        cosine = dict(ranks["bigram"])[winner]
        self.assertGreater(cosine, 0)
        out = narrow.build(rows)
        self.assertTrue(out[0]["correct"])
        x = out[0]["features"]
        self.assertEqual(x[3], cosine)
        self.assertAlmostEqual(x[4], .5)
        self.assertAlmostEqual(x[5], score/(5/61))
        self.assertAlmostEqual(x[6], (score-ranks["rrf"][1][1])/(5/61))
        self.assertAlmostEqual(x[7], 3/5)
        self.assertTrue(all(r["features"] is None for r in out[1:]))

    def test_invalid_cohort_fails_closed(self):
        a = pair("a", (P,), (P,))
        b = pair("b", (PS,), (PS,))
        for fields in [dict(q=a["q"]), dict(doc=a["doc"]), dict(literal=1),
                       dict(asof="bad"), dict(available="2019-02-29"), dict(year=2022)]:
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                narrow.build([a, dict(b, **fields)])


if __name__ == "__main__":
    unittest.main()
