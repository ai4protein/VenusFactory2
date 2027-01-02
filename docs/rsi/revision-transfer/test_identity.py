"""Test disjoint admission using invented calendars. No outcomes are needed."""
from collections import Counter
from copy import deepcopy
from datetime import date, timedelta
from unittest import TestCase

import identity as links
import schema as setup
import screen
import source as s
import split_check as second


def sample(i, edition=1):
    row = dict(doi="10.1101/fictitious-"+str(i), title="About a protein "+str(i),
               version=edition, abstract="A summary", category="bioinformatics",
               server="bioRxiv", date="2019-03-01", published="NA")
    return s.project(row, next(s.periods()))


def example():
    result = {}
    days = [date(2019, 1, 1)+timedelta(days=2*i) for i in range(120)]
    days += [date(2019, 10, 1)+timedelta(days=i % 90) for i in range(120)]
    days += [date(2023, 1, 1)+timedelta(days=3*i//4) for i in range(240)]
    days += [date(2023, 7, 1)+timedelta(days=i) for i in range(120)]
    days += [date(2024+t//12, t % 12+1, i+1) for t in range(30) for i in range(20)]
    for subject in s.SUBJECTS:
        for i, day in enumerate(days):
            key = s.fingerprint(str((subject, day.isoformat(), i)))
            result[key] = setup.Initial(subject, day, 8, 110+(i % 20)*6, i % 2)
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
            links.gather([("bioinformatics", paper), ("cancer_biology", paper)])
        later = sample(8, 2)
        later["date"] = "2019-01-18"
        frames, _ = links.gather([("bioinformatics", item) for item in (later, paper)])
        self.assertEqual(links.reason(frames[paper["work"]]), "reversed_dates")

    def test_conservative_history_union(self):
        a, b, c, d = (sample(i) for i in range(4))
        bridge = sample(4, 2)
        b["titles"] = a["titles"]
        bridge["titles"] = c["titles"]
        feed = [("bioinformatics", row) for row in (a, b, c, d, bridge)]
        registry, aliases = links.gather(feed)
        matched = {"old": {bridge["ids"][0], a["ids"][1]}}
        keep, result = links.screen(registry, aliases, matched)
        self.assertEqual(keep, {d["work"]})
        self.assertEqual((result["ambiguous"], result["linked"], result["both"]), (2, 3, 2))
        self.assertEqual(result["statuses"], {"candidate": 4, "no_first": 1})
        self.assertEqual(set(setup.first_only(registry, keep)), keep)

    def test_follow_up_only_pages_cannot_supply_cases(self):
        for day in [date(2020, 1, 1), date(2020, 6, 30), date(2021, 6, 30), date(2022, 11, 11),
                    date(2026, 7, 1), date(2026, 12, 31)]:
            with self.subTest(day=day):
                self.assertEqual(links.reason({1: (s.SUBJECTS[0], day, (8, 170, 0, 1))}), "outside")
                with self.assertRaises(ValueError):
                    setup.Initial(s.SUBJECTS[0], day, 8, 170, 0)

    def test_invalid_alias_and_missing_text(self):
        entry = sample(1)
        entry["titles"] = ["title text"]
        with self.assertRaises(ValueError):
            links.aliases(entry)
        row = ("bioinformatics", date(2019, 1, 1), (8, 0, 1, 0))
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
        self.assertEqual({self.records[k].field for k in used}, {"bioinformatics"})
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
        records = {k: v for k, v in self.records.items() if v.day >= date(2024, 1, 1)}
        plan, report = setup.allocate(records)
        second.verify(records, plan, report)
        self.assertFalse(report["sufficient"])
        self.assertIn("teaching wave 4", report["failures"])
        self.assertIn("cancer_biology support", report["failures"])
        self.assertEqual(plan["fields"]["bioinformatics"][0][1], [])

    def test_replay_detects_swapped_targets_and_changed_admission(self):
        plan = deepcopy(self.plan)
        row = plan["fields"]["cancer_biology"][0][0]
        row[0], row[1] = row[1], row[0]
        with self.assertRaises(ValueError):
            second.verify(self.records, plan, self.receipt)
        with self.assertRaises(ValueError):
            second.verify(self.records, self.plan, dict(self.receipt, sufficient=False))

    def test_wave_boundaries_and_long_gap(self):
        days = [(1, 1), (2, 14), (2, 15), (3, 31), (4, 1), (5, 15), (5, 16), (6, 30), (7, 1)]
        inputs = {f"{i}": setup.Initial(s.SUBJECTS[0], date(2023, m, d), 8, 170, 1)
                  for i, (m, d) in enumerate(days)}
        for k, point in list(inputs.items()):
            inputs["t"+k] = setup.Initial(s.SUBJECTS[1], point.day, 8, 170, 1)
        train, bank, teaching, held, prior = setup.split(inputs)
        self.assertFalse(train or bank or any(held.values()))
        self.assertEqual([sorted(group) for group in teaching], [["0", "1"], ["2", "3"], ["4", "5"], ["6", "7"]])
        self.assertEqual(prior[s.SUBJECTS[0]], {"8"})
        self.assertEqual(prior[s.SUBJECTS[1]], {"t"+str(i) for i in range(9)})
        plan, receipt = setup.allocate(inputs)
        second.verify(inputs, plan, receipt)
        self.assertFalse(receipt["sufficient"])

    def test_no_same_day_information(self):
        day = date(2024, 10, 1)
        pool = {n: setup.Initial("cancer_biology", day-timedelta(days=n), 17, 190, 1)
                for n in (0, 179, 180, 181, 182, 183, 184)}
        self.assertEqual(setup.match(pool, set(pool)-{0}, [0], False), [184, 183, 182, 181])

    def test_strata_include_boundaries(self):
        values = [setup.Initial("bioinformatics", date(2023, 1, 1), 15, n, flag).stratum
                  for flag in (0, 1) for n in (124, 125, 199, 200)]
        self.assertEqual(values, [0, 1, 1, 2, 3, 4, 4, 5])


class RepeatedPages(TestCase):
    def test_incompatible_or_separate_occurrences_stop_the_intake(self):
        base = sample(7)
        first, other = s.SUBJECTS
        rows = [(first, "p", [base])]
        for field, name, row in (
            (first, "p", dict(base, titles=sample(6)["titles"])),
            (first, "p", dict(base, date="2019-03-02")),
            (first, "p", dict(base, first=(2, 4, 1, 1))),
            (first, "p", dict(base, ids=base["ids"][:1])),
            (first, "p2", base), (other, "p", base),
        ):
            with self.subTest(field=field, page=name), self.assertRaisesRegex(ValueError, "cross-page"):
                list(screen.unique(rows+[(field, name, [row])], Counter()))

    def test_repeated_ineligible_edition_linked_through_an_unselected_paper(self):
        clean, linked = sample(8), sample(9)
        missing = sample(10, 2)
        bridge = sample(11, 3)
        bridge["titles"] = missing["titles"]+linked["titles"]
        row = [clean, linked, bridge, missing, deepcopy(missing), deepcopy(missing)]
        repeated = Counter()
        records, tags = links.gather(screen.unique([(s.SUBJECTS[0], "page", row)], repeated))
        self.assertEqual(repeated, {(missing["work"], 2): 2})
        for prior in (False, True):
            old = {"window": {bridge["ids"][0]} if prior else set()}
            private, report = screen.primary(records, tags, old, repeated)
            self.assertEqual(set(private["metadata"]), {clean["work"]})
            stats = report["linkage"]
            self.assertEqual((stats["repeat_component"], stats["excluded_for_repeat"]), (1, int(not prior)))
            self.assertEqual(stats["unique_pairs"]+stats["extra_rows"], len(row))
            self.assertEqual((stats["repeated_pairs"], stats["repeated_works"]), (1, 1))
            self.assertEqual(stats["linked"], int(prior))

    def test_two_repeated_pairs_can_refer_to_one_work(self):
        clean, a, b, c = sample(1), sample(2), sample(2, 2), sample(3)
        c["titles"] = b["titles"]
        repeated = Counter()
        page = (s.SUBJECTS[0], "p", [a, b, clean, c, a, b])
        records, tags = links.gather(screen.unique([page], repeated))
        data, summary = screen.primary(records, tags, {"window": set()}, repeated)
        self.assertEqual(set(data["metadata"]), {clean["work"]})
        counts = summary["linkage"]
        self.assertEqual((counts["repeated_pairs"], counts["repeated_works"]), (2, 1))
        self.assertEqual((counts["repeat_component"], counts["excluded_for_repeat"]), (2, 0))
        self.assertEqual(counts["ambiguous"], 2)
