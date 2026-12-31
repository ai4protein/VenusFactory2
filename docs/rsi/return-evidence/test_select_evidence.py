"""Prospective illustration, without an earlier writer or a publication."""
from copy import deepcopy
from unittest.mock import patch
import unittest

import select_evidence as s
from test_full_wave import synthetic, point, t, cases, wave


def historical():
    series, rows = [], []
    for block in t.BLOCKS:
        for name in cases.OLD:
            offers = [None, t.p.INITIAL.export(), None, dict(t.p.START, select=str(block + 1) + "r"), None]
            series.append(dict(block=block, arm=name, offers=offers))
            for k, offer in enumerate(offers, 1):
                if k == 1 and name != "matched":
                    continue
                key = f"index25-{block:02}-{'shared' if k == 1 else name}-{k}"
                rows.append(dict(case=key, status="valid" if offer else "failed_delivery", rule=offer))
    return series, rows


class Eligibility(unittest.TestCase):
    def test_unmet(self):
        with patch.object(s, "document", return_value={"eligible": False}):
            with self.assertRaises(ValueError):
                s.spec("x", "y", "z")
            with self.assertRaises(ValueError):
                s.assemble("x", [], [])
        with self.assertRaises(ValueError):
            s.run(["--launch"])

    def test_what_was_shown(self):
        def example(chosen, option, y):
            data = dict.fromkeys(s.replay.COLUMNS, 0)
            data.update(y=y, r=(option - 1) * 1000, w=1000 * int(chosen == option))
            return chosen, 0, tuple(data.values())
        examples = [example(0, 1, 50), example(1, 1, -63), example(2, 2, -25),
                    example(2, 1, -100), example(0, 1, 0), example(1, 2, 50)]
        self.assertEqual(s.describe(examples), dict(missed=1, harmful_install=1, harmful_return=1, other=3))
        with self.assertRaises(ValueError):
            s.describe(examples[1:])
        with self.assertRaises(ValueError):
            s.kind((2, 0, examples[2][2][:-1] + (0, 0)))

    def test_order_is_not_evidence(self):
        x = tuple(point(k) for k in range(6))
        self.assertEqual(cases.difference(x, x[::-1]), 0)
        sources = [dict.fromkeys(cases.ARMS, x) for _ in range(12)]
        sample = [(j // 2, None) for j in range(384)]
        rows = s.composition(sources, sample)
        self.assertEqual(len(rows), 108)
        self.assertTrue(all(v["journals"] == 3 and v["distinct_examples"] == 1 for v in rows))
        sources[0]["initial"] = x[::-1]
        with self.assertRaises(ValueError):
            s.composition(sources, sample)

    def test_complete_first_wave(self):
        vectors, flags, groups = synthetic()
        data = wave.lessons(groups, vectors, flags)
        report, _, programs = t.baseline(data)
        scores = wave.LargeWave(t.fit_articles(data["fit"]), data["first"])
        books, counts = wave.first_wave(programs, scores)
        series, rows = historical()
        selectors = cases.selectors(series)
        raw = s.original.original(rows)
        self.assertEqual(len(rows), 156)
        self.assertEqual(raw[11]["paired5"], "12r")
        self.assertEqual(raw, [{k: v.encode() if v else None for k, v in d.items()} for d in selectors])
        picked, result = cases.compare(books, selectors)
        mirror = s.replay.History(vectors, flags)
        other = s.replay.verify_first(mirror, report, groups, counts)
        neighbors = s.original.verify(other, raw, picked, result)
        self.assertEqual(neighbors["paired5"]["changed"], 0)
        self.assertEqual(neighbors["paired3"]["changed"], 0)
        self.assertFalse(result["passed"])
        self.assertIn("weak_displaced5", result["unmet"])
        self.assertIn("weak_withheld5", result["unmet"])
        tampered = deepcopy(result)
        tampered["selections"][0]["initial"]["shown"] = "0" * 64
        with self.assertRaises(ValueError):
            s.original.verify(other, raw, picked, tampered)
        self.assertEqual(len(s.composition(picked, data["first"])), 108)
        if not counts["failed"]:
            first = dict(eligible=True, unmet=[], seal="synthetic", controls=report, teaching=counts)
            with (patch.object(s, "document", side_effect=[first, {"plan": "x"}]),
                  patch.object(s.stage, "matrices", return_value=(vectors, flags, groups))):
                check, _ = s.assemble("n", series, rows)
            self.assertEqual(check["adjacent"], neighbors)
            self.assertFalse(check["persistence_possible"] or check["passed"])


if __name__ == "__main__":
    unittest.main()
