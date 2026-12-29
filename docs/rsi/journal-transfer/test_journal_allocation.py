"""Synthetic evidence for cross-frame exclusion and schedule checks."""

from collections import Counter
from copy import deepcopy
import unittest
from unittest.mock import patch

import journal_allocation as a
from journal_allocation import eligible as e, source, role


def record(n, author=None, year=1999, title=None, projected=True):
    return [
        str(n),
        [],
        title or str(n),
        str(n),
        [],
        ["j" + str(n), [], []],
        [year, [author or str(n)], [], [], None] if projected else None,
    ]


def article(slot, g, year=1999, name=None):
    return e.Article(slot, str(slot), year, (name or str(slot),), g)


class Recovery(unittest.TestCase):
    def test_year(self):
        self.assertEqual(
            [article(i, "g", i).phase for i in (1980, 1999, 2000, 2001, 2006)], [0, 0, 0, 1, 1]
        )

    def test_recover_signatures_and_aliases(self):
        rows = [record(0), record(1, projected=False), record(2)]
        rows[0][5][1] = ["a"]
        rows[1][5][1] = ["a", "b"]
        rows[2][5][1] = ["b"]
        hist = e.h.History(set(), set(), e.h.Journals(), {})
        with patch.multiple(
            source, SIZES=(2, 1), NAMES=(1, 1), WORKS=(1, 1), stream=lambda _: enumerate(rows)
        ):
            self.assertEqual(e.recover([], hist, {0, 2}), {"0", "2"})
            r = hist.journals.label("j0")
            self.assertEqual(hist.journals.label("j2"), r)
            self.assertEqual(hist.journals.labels[r], {"old_role", "first_role", "second_role"})
            rows[2][6][1] = ["0"]
            with self.assertRaises(ValueError):
                e.recover([], hist, {0, 2})

    def test_losses_use_disjoint_denominators(self):
        hist = e.h.History(set(), {"c0", "shared"}, e.h.Journals(), {})
        rows = [
            record(0, "shared"),
            record(1, "c0"),
            record(2, "new0"),
            record(3),
            record(4),
            record(5),
            record(6),
            record(7, projected=False),
        ]
        rows[4][1] = ["m1", "m2"]
        rows[5][4] = [["x", "x"], ["y", "y"]]
        with (
            patch.object(source, "stream", lambda _: enumerate(rows)),
            patch.object(e.h, "namespaced", lambda _: []),
        ):
            views, _, f = e.candidates([], hist, {0}, {"shared", "new0"})
        self.assertEqual(set(views), {3, 6})
        self.assertEqual(f["frame"], dict(records=8, projected=7))
        self.assertEqual(
            f["ordered"], dict(assigned=1, ambiguous_aliases=2, citation_author=1, linkage_author=1)
        )
        self.assertEqual(f["author_matches"], dict(citation_author=2, linkage_author=2))

    def test_both_holders_and_link_to_ineligible(self):
        rows = [
            record(0, title="x"),
            record(1, title="x"),
            record(2, title="y"),
            record(3, title="y", projected=False),
            record(4),
            record(5),
        ]
        slots = [0, 1, 2, 4, 5]
        views = {i: e.prior.scheduled(rows[i]) for i in slots}
        holder = e.prior.Multiplicity()
        for i in slots:
            holder.add(i, rows[i])
        flow = {"ordered": Counter(), "frame": {"projected": 5}}
        with (
            patch.object(source, "stream", lambda _: enumerate(rows)),
            patch.object(e.h, "inventory", lambda _: {}),
            patch.object(e.h, "catalogue_hits", lambda x, y: ["older"] if x["i"] == "4" else []),
        ):
            self.assertEqual(e.distinct([], views, holder, flow), {5})
        self.assertEqual(flow["ordered"], dict(repeated=3, earlier_inventory=1, admitted=1))
        self.assertEqual(flow["repeated_fields"], {"unicode": 3})


class Allocation(unittest.TestCase):
    def test_minimum_and_rotation(self):
        groups = role.group_sizes([500, 161])
        self.assertEqual(groups["target"], list(range(524, 661)))
        self.assertEqual(groups["fifth"]["learn"][0], list(range(404, 408)))
        self.assertEqual(groups["fifth"]["assess"], list(range(420, 500)))
        self.assertEqual(len(role.rotations(groups, 661)), 641)
        self.assertIsNone(role.group_sizes([499, 161]))
        self.assertIsNone(role.group_sizes([500, 127]))

    def test_same_journal_allocated_once(self):
        members = {
            (p, "g"): [article(100 * p + i, "g", 2000 + p) for i in range(24)] for p in (0, 1)
        }
        book, stats = role.assign(members)
        x = role.audit(book, stats, {"g": []})
        self.assertEqual(sum(x["counts"]), 1)
        self.assertEqual(stats["shared"], 1)
        self.assertEqual(x["selected_articles"], 24)

    def test_same_author_excludes_second_component(self):
        m = {
            (0, g): [article(100 * z + i, g, name="same" if i == 0 else None) for i in range(24)]
            for z, g in enumerate(("g", "h"))
        }
        book, stats = role.assign(m)
        self.assertEqual(len(book), 1)
        self.assertEqual(stats["disposition"]["insufficient"], 1)

    def test_union_flags(self):
        ok = dict(first_role=5, second_role=7, old_role=10)
        a.check_historical(15, ok)
        for bad in (6, 13, False):
            with self.assertRaises(ValueError):
                a.check_historical(15, dict(ok, old_role=bad))

    def test_coverage_reconciles_every_role(self):
        rows = {}
        for name, (start, end) in a.BANDS.items():
            n = end - start
            rows[name] = dict(
                components=n,
                prior=2,
                new=n - 2,
                tied=3,
                first=1990 if start < 500 else 2001,
                last=2000 if start < 500 else 2006,
            )
        info = dict(
            historical_journals=[dict(old_role=6), dict(old_role=4)], boundaries=dict(tied=15)
        )
        a.verify_bands(rows, info)
        for k, v in [("new", 0), ("prior", True), ("first", 2000), ("last", 2007), ("tied", 4)]:
            d = deepcopy(rows)
            d["terminal"][k] = v
            with self.assertRaises(ValueError):
                a.verify_bands(d, info)

    def test_history_component_count_bounds(self):
        with self.assertRaises(ValueError):
            a.check_historical(7, dict(first_role=4, second_role=5, old_role=8))
