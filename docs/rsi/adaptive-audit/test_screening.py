from types import SimpleNamespace
import json
import unittest
import zlib
from unittest.mock import patch

import past_identity as p
import screen_records as s


def row(number, author, title, venue="v"):
    return [str(number), [], title, "latin"+title, [], [venue, ["issn"], []],
            [2014, [author], [], [], "key"] if author else None]


class IdentityTests(unittest.TestCase):
    def test_offset_and_repeated_slot(self):
        one = dict(panels=[list(range(12)), list(range(12, 24))])
        self.assertEqual(p.positions([one], 10), set(range(10, 34)))
        with self.assertRaises(ValueError):
            p.positions([one, one], 0)
        one["panels"][1][4] = -1
        with self.assertRaises(ValueError):
            p.positions([one], 10)

    def test_role_checks_and_earlier_article(self):
        q = row(7, "A", "a"*64)
        self.assertEqual(s.classify(q, {"A"}, set())[0], "prior_author")
        q[1].extend(["PMC1", "PMC2"])
        self.assertEqual(s.classify(q, set(), set())[0], "ambiguous")
        q[1].clear()
        q[3], q[-1][-1] = "b"*64, "c"*64
        key = s.h.compact("t" + q[2])
        self.assertEqual(s.classify(q, set(), {key})[0], "prior_record")
        self.assertEqual(s.classify(q, set(), set())[1]["i"], "7")

    def test_historical_row_numbers_cannot_hide_overlap(self):
        q = row(3, "A", "a")
        obj = s.old.Multiplicity()
        obj.add(0, q)
        obj.scan(0, q)
        self.assertFalse(obj.taken)
        obj.scan(-1, q)
        self.assertIn("med", obj.taken[0])
        obj.scan(1, row(4, None, "a"))
        self.assertIn("unicode", obj.taken[0])

    def test_duplicate_on_both_sides_and_alias_union(self):
        table = s.h.Journals()
        table.add(("v", ["issn"], []), {"allocation_2"})
        known = SimpleNamespace(journals=table, aliases=set())
        rows = list(enumerate([row(1, "A", "same"), row(2, "B", "same"), row(3, "C", "third", "v2"),
                               row(4, "blocked", "last"), row(5, None, "none")]))
        with patch.object(s.h, "namespaced", return_value=()):
            flow, views, pending, dups = s.filter_candidates(rows, known, {"blocked"})
        self.assertEqual(flow, {"prior_author": 1})
        self.assertEqual(set(dups.taken), {0, 1})
        with patch.object(s.h, "catalogue_hits", return_value=[]):
            excluded, _, _ = s.remove_others(views, dups, {})
        groups, years = s.retained(pending, excluded, table)
        self.assertEqual(years, {"2014": 1})
        rows = json.loads(s.encode(groups))
        self.assertEqual(rows[0][1:], [True, [[2, 2014, ["C"]]]])

    def test_reject_noncanonical_envelope(self):
        raw = b"example"
        c = zlib.compress(raw)
        key = s.digest(raw)
        self.assertEqual(s.unpack(c, len(raw), key), raw)
        for v in (c[:-1], c + c):
            with self.assertRaises(ValueError):
                s.unpack(v, len(raw), key)
        for n in (0, len(raw) + 1, len(raw) - 1):
            with self.assertRaises(ValueError):
                s.unpack(c, n, key)

    def test_capacity_is_preliminary(self):
        groups = {"A": [[i, 2014, ["A"], False] for i in range(24)],
                  "B": [[i, 2015, ["B"], True] for i in range(23)]}
        v = s.counts(groups)
        self.assertEqual(v["all"]["papers"], 47)
        self.assertEqual(v["early"]["outside_prior_allocations"], 1)
        self.assertNotIn("eligible_before_author_check", v["late"])


if __name__ == "__main__":
    unittest.main()
