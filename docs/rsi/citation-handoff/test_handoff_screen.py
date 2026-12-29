"""Contrived bibliographic identities only, with no remote or article access."""
from collections import defaultdict
import unittest

import handoff_screen as f
from history_guard import History, identities, strict_events


def item(n, series="New journal", **extra):
    return dict(dict(
        i=str(n), c="PMC" + str(n), d=f.key(f"doi{n}"), t=f.key(f"t{n}"), review=False,
        ascii=f.key(f"a{n}"), date="2018-02-05", venue=f.key(series),
        serials=["10000001"], withheld=False,
    ), **extra)


def old(rows, roles=None, markers=None):
    return History(rows, roles or {}, set(), markers or [], {})


def screen(past, current):
    return f.admit(past, current, defaultdict(set))


class Admission(unittest.TestCase):
    def test_missing_or_untyped_flags_fail_closed(self):
        for bad in (None, "true", 1, 0):
            row = item(1, withheld=bad)
            with self.assertRaises(ValueError):
                screen(old([]), [row])
        del row["withheld"]
        with self.assertRaises(ValueError):
            screen(old([]), [row])

    def test_withheld_copies_and_cross_year_repetition(self):
        for field in f.MATCH:
            row = item(1)
            other = item(2, withheld=True, date="2024-09-25", **{field: row[field]})
            pool, facts = screen(old([]), [row, other, item(3, withheld=True, date="")])
            self.assertEqual(pool, [])
            self.assertEqual(facts["steps"]["withheld"], 2)
            self.assertEqual(facts["any_overlap"]["repeat_" + field], 2)
            with self.assertRaises(ValueError):
                screen(old([]), [item(4, date="")])

    def test_withheld_bridge_propagates_all_historical_roles(self):
        prior = [
            item(1, "Old name", serials=["21111111"]),
            item(2, "Another", serials=["32222222"]),
        ]
        rows = [
            item(3, "Late name", serials=["43333333"]),
            item(4, "Old name", serials=["43333333", "32222222"], withheld=True),
            item(5, "Different", serials=["54444444"]),
        ]
        marks = {"1": {"pilot"}, "2": {"scheduled", "requested"}}
        expected, flow = screen(old(prior, marks), rows)
        self.assertEqual([r["i"] for r in expected], ["5"])
        self.assertEqual(flow["prior_components"]["pilot"], 1)
        self.assertEqual(flow["any_overlap"]["scheduled_journal"], 2)
        self.assertEqual(flow["any_overlap"]["pilot_journal"], 2)
        self.assertEqual(screen(old(prior[::-1], marks), rows[::-1]), (expected, flow))

    def test_earlier_metadata_is_distinct_from_a_requested_journal(self):
        prior = [item(1), item(2, "Old", serials=["21111111"])]
        rows = [item(3), item(4, "Old", serials=["21111111"]), item(5, "Unseen", serials=["32222222"])]
        pool, facts = screen(old(prior, {"2": {"scheduled"}}), rows)
        self.assertEqual({r["i"]: r["in_metadata"] for r in pool}, {"3": True, "5": False})
        self.assertEqual(facts["steps"]["scheduled_journal"], 1)
        self.assertEqual(facts["metadata_only"]["papers"], 1)
        self.assertEqual(facts["new"]["papers"], 1)

    def test_full_inventory_including_prior_targets(self):
        prior = [item(1, "Archive", serials=["21111111"])]
        for field in f.MATCH:
            rows = [item(2, **{field: prior[0][field]}), item(3)]
            result, facts = screen(old(prior, markers=[{f.key("med/3")}]), rows)
            self.assertFalse(result)
            self.assertEqual(facts["steps"]["title_frame_" + field], 1)
            self.assertEqual(facts["steps"]["past_citation"], 1)

    def test_small_design_contributes_authors_and_distinct_targets(self):
        markers = [[f.key(str(i))] for i in range(7)]
        a, b, t = identities({"authors": [f.key("a"), f.key("b")], "issn": ["1234567X"],
                              "contexts": 7, "markers": markers})
        self.assertEqual((len(a), len(b), len(t)), (2, 1, 7))
        self.assertEqual(a & {f.key("a")}, {f.key("a")})
        self.assertEqual(len(set(t)), 7)

    def test_different_dates_define_eligibility(self):
        pool = [dict(item(i, date=day), cluster="a")
                for i, day in enumerate(["2018-01-01", "2018-01-01", "2023-01-01", "2024-01-01"])]
        self.assertEqual(f.periods(pool)["early"], 0)
        self.assertEqual(f.periods(pool)["late_only"], 1)
        pool.append(dict(item(5, date="2018-02-01"), cluster="a"))
        self.assertEqual(f.periods(pool)["both"], 1)


class Ledger(unittest.TestCase):
    def test_no_further_attempt_after_completion(self):
        def attempt(i, event):
            return [dict(attempt=i, query="x", event=s) for s in ("start", event)]

        self.assertEqual(strict_events(attempt(1, "failed") + attempt(2, "ok")), {"x"})
        for event in ("failed", "ok", "interrupted"):
            with self.assertRaises(ValueError):
                strict_events(attempt(1, "ok") + attempt(2, event))
        with self.assertRaises(ValueError):
            strict_events(attempt(1, "failed"))


if __name__ == "__main__":
    unittest.main()
