"""Test disjoint admission using invented calendars. No outcomes are needed."""
from copy import deepcopy
from datetime import date, timedelta
from unittest import TestCase

import identity as links
import schema as setup
import source as s
import split_check as second


def sample(i, edition=1):
    row = dict(doi="10.1101/fictitious-"+str(i), title="About a protein "+str(i),
               version=edition, abstract="A summary", category="biochemistry",
               server="bioRxiv", date="2020-03-01", published="NA")
    return s.project(row, next(s.periods()))


def example():
    result = {}
    for subject in s.SUBJECTS:
        for year in range(2020, 2025):
            for month in range(1, 13):
                for i in range(20):
                    k = s.fingerprint(str((year, month, subject, i)))
                    result[k] = setup.Initial(subject, date(year, month, i+1), 8, 110+i*6, i % 2)
    return result


class Identities(TestCase):
    def test_chains_through_unselected_papers(self):
        graph = {"a": {"x"}, "b": {"x", "y"}, "c": {"y"}, "d": {"z"}, "e": set()}
        expected = {frozenset(k) for k in ("abc", "d", "e")}
        self.assertEqual(links.components(graph), expected)
        self.assertEqual(links.traverse(graph), expected)

    def test_duplicate_version_disallows_an_incomplete_frame(self):
        paper = sample(8)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            links.gather([("biochemistry", paper), ("biophysics", paper)])
        later = sample(8, 2)
        later["date"] = "2020-01-18"
        frames, _ = links.gather([("biochemistry", item) for item in (later, paper)])
        self.assertEqual(links.reason(frames[paper["work"]]), "reversed_dates")

    def test_conservative_history_union(self):
        a, b, c, d = (sample(i) for i in range(4))
        bridge = sample(4, 2)
        b["titles"] = a["titles"]
        bridge["titles"] = c["titles"]
        feed = [("biochemistry", row) for row in (a, b, c, d, bridge)]
        registry, aliases = links.gather(feed)
        matched = {"old": {bridge["ids"][0], a["ids"][1]}}
        keep, result = links.screen(registry, aliases, matched)
        self.assertEqual(keep, {d["work"]})
        self.assertEqual((result["ambiguous"], result["linked"], result["both"]), (2, 3, 2))
        self.assertEqual(result["statuses"], {"candidate": 4, "no_first": 1})
        self.assertEqual(set(setup.first_only(registry, keep)), keep)

    def test_invalid_alias_and_missing_text(self):
        entry = sample(1)
        entry["titles"] = ["title text"]
        with self.assertRaises(ValueError):
            links.aliases(entry)
        row = ("biochemistry", date(2020, 1, 1), (8, 0, 1, 0))
        self.assertEqual(links.reason({1: row}), "incomplete")


class Allocation(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = example()
        cls.plan, cls.receipt = setup.allocate(cls.records)

    def test_calendar_and_cross_field_isolation(self):
        plan, report = self.plan, self.receipt
        self.assertTrue(report["sufficient"])
        second.verify(self.records, plan, report)
        self.assertEqual((report["fit"], report["bank"], report["teaching"]), (80, 40, [60]*4))
        used = set(plan["fit"]+plan["bank"])
        for wave in plan["waves"]:
            used.update(k for k, _ in wave)
        self.assertEqual({self.records[k].field for k in used}, {"biochemistry"})
        for field, rows in plan["fields"].items():
            self.assertEqual(report["evaluation"][field]["targets"], 300)
            self.assertEqual(len(rows), 90)
            for group, support in rows:
                self.assertTrue(used.isdisjoint(group+support))
                used.update(group+support)
                self.assertTrue(all(self.records[k].field == field for k in group+support))
                dates = [self.records[k].day for k in support]
                self.assertEqual(dates, sorted(set(dates)))
                self.assertLess(dates[-1]+timedelta(days=180), self.records[group[0]].month)

    def test_input_order_does_not_change_roles(self):
        backward = dict(reversed(self.records.items()))
        self.assertEqual(setup.allocate(backward), (self.plan, self.receipt))

    def test_scarcity_fails_without_substitution(self):
        records = {k: v for k, v in self.records.items() if v.day >= date(2022, 7, 1)}
        plan, report = setup.allocate(records)
        second.verify(records, plan, report)
        self.assertFalse(report["sufficient"])
        self.assertIn("teaching wave 4", report["failures"])
        self.assertIn("biophysics support", report["failures"])
        self.assertEqual(plan["fields"]["biochemistry"][0][1], [])

    def test_replay_detects_swapped_targets_and_changed_admission(self):
        plan = deepcopy(self.plan)
        row = plan["fields"]["biophysics"][0][0]
        row[0], row[1] = row[1], row[0]
        with self.assertRaises(ValueError):
            second.verify(self.records, plan, self.receipt)
        with self.assertRaises(ValueError):
            second.verify(self.records, self.plan, dict(self.receipt, sufficient=False))

    def test_no_same_day_information(self):
        day = date(2024, 10, 1)
        pool = {n: setup.Initial("biophysics", day-timedelta(days=n), 17, 190, 1)
                for n in (0, 179, 180, 181, 182, 183, 184)}
        self.assertEqual(setup.match(pool, set(pool)-{0}, [0], False), [184, 183, 182, 181])

    def test_strata_include_boundaries(self):
        values = [setup.Initial("biochemistry", date(2022, 1, 1), 15, n, flag).stratum
                  for flag in (0, 1) for n in (124, 125, 199, 200)]
        self.assertEqual(values, [0, 1, 1, 2, 3, 4, 4, 5])
