"""Synthetic component, coverage and privacy checks for the lag screen."""
from copy import deepcopy
from hashlib import sha256
import json
import unittest

from lag_screen import screen
from residue import Exclusions


def token(value):
    return sha256(str(value).encode("ascii")).hexdigest()


def paper(i, **changes):
    row = dict(number=str(i), year=2022, title=token(f"title-{i}"), doi=token(f"doi-{i}"),
               venue=token(f"venue-{i}"), date="2022-02-07", electronic="2022-02-07",
               indexed="2022-02-08", links=[], others=[], literal=True, elife=False,
               ambiguous=False)
    row.update(changes)
    return row


def previous(**values):
    return Exclusions(*(frozenset(values.get(k, ())) for k in
                        ("numbers", "titles", "dois", "eligible_venues", "excluded_venues")))


class LagScreenTests(unittest.TestCase):
    def setUp(self):
        self.prior = tuple(set() for _ in range(5))
        self.probe = set()
        self.previous = previous()

    def apply(self, rows):
        return screen(rows, self.prior, self.probe, self.previous)

    def excluded(self, rows, reason):
        kept, info = self.apply(rows)
        self.assertEqual(kept, [])
        self.assertEqual(info["components"], {reason: 1})
        self.assertEqual(info["flow"], {reason: len(rows)})

    def test_numeric_order_immutable_rows_and_index_blindness(self):
        rows = [paper(100, indexed="2021-12-31"), paper(2, indexed="2022-02-07"),
                paper(19, year=2023, indexed="2025-12-31")]
        before = deepcopy(rows)
        kept, info = self.apply(rows)
        self.assertEqual(rows, before)
        self.assertEqual([r["number"] for r in kept], ["2", "19", "100"])
        for x, y in zip(kept, (rows[1], rows[2], rows[0]), strict=True):
            self.assertIs(x, y)
        changed = [dict(r, indexed="2022-04-01") for r in rows[::-1]]
        self.assertEqual(info, self.apply(changed)[1])
        encoded = json.dumps(info, allow_nan=False)
        self.assertEqual(json.loads(encoded), info)
        for row in rows:
            for k in ("venue", "title", "doi", "date", "indexed"):
                self.assertNotIn(row[k], encoded)

    def test_all_legacy_keys_and_probe_domains(self):
        row = paper(42)
        for idx, value, reason in ((0, "42", "known_number"),
                                   (1, bytes.fromhex(row["title"]), "known_title"),
                                   (2, row["doi"], "known_doi"),
                                   (3, row["venue"], "evaluated_journal")):
            with self.subTest(reason=reason):
                self.prior[idx].add(value)
                self.excluded([row], reason)
                self.prior[idx].clear()
        for key in (token("42"), row["title"], row["doi"]):
            self.probe = {key}
            self.excluded([row], "schema")
        self.probe = {token("ppr193")}
        self.excluded([paper(42, links=["PPR193"])], "schema")

    def test_previous_venues_including_discarded_and_dual_membership(self):
        row = paper(8)
        venue = row["venue"]
        self.prior[4].add(venue)
        for yes, no, reason in (([venue], [], "previous_eligible_venue"),
                                ([], [venue], "previous_excluded_venue"),
                                ([venue], [venue], "previous_both_venues")):
            with self.subTest(reason=reason):
                self.previous = previous(eligible_venues=yes, excluded_venues=no)
                self.excluded([row], reason)
        self.previous = previous()
        self.prior[3].add(venue)
        self.excluded([row], "evaluated_journal")

    def test_previous_aliases_and_unreturned_references(self):
        row = paper(8)
        for name, value in (("numbers", "8"), ("titles", row["title"]), ("dois", row["doi"])):
            self.previous = previous(**{name: [value]})
            self.excluded([row], "previous_"+name)
        self.previous = previous(numbers=["PPR61"])
        self.excluded([paper(8, others=["PPR61"])], "previous_numbers")

    def test_transitive_group_before_filtering_or_overlap(self):
        a = paper(1)
        b = paper(2, title=a["title"], indexed="")
        c = paper(3, doi=b["doi"], links=["PPR90"])
        d = paper(4, others=["PPR90"], literal=False)
        group = [a, b, c, d]
        self.excluded(group, "multiple_records")
        self.previous = previous(excluded_venues=[d["venue"]])
        self.excluded(group[::-1], "previous_excluded_venue")
        self.previous = previous(dois=[d["doi"]])
        self.excluded(group, "previous_dois")
        self.prior[1].add(bytes.fromhex(d["title"]))
        self.excluded(group[::-1], "known_title")
        kept, info = self.apply([paper(5), *group])
        self.assertEqual(kept, [paper(5)])
        self.assertEqual(info["flow"], {"known_title": 4, "eligible": 1})
        self.assertEqual(info["components"], {"known_title": 1, "eligible": 1})

    def test_eligibility_conditions(self):
        for reason, changes in (
            ("survey_publisher", dict(elife=True)),
            ("survey_publisher", dict(venue=token("101579614"))),
            ("missing_journal", dict(venue="")),
            ("ambiguous_link", dict(ambiguous=True)),
            ("ambiguous_link", dict(links=["PPR321"])),
            ("ambiguous_link", dict(others=["PPR77"])),
            ("missing_title", dict(title="")),
            ("missing_doi", dict(doi="")),
            ("nonliteral", dict(literal=False)),
            ("missing_publication_date", dict(date="")),
            ("missing_publication_date", dict(electronic="")),
            ("missing_publication_date", dict(date="", electronic="")),
            ("publication_disagreement", dict(electronic="2022-02-06")),
            ("missing_index_date", dict(indexed="")),
        ):
            with self.subTest(reason=reason, changes=changes):
                self.excluded([paper(1, **changes)], reason)

    def test_training_overlap_and_histogram(self):
        venue = token("seen")
        self.prior[4].update([venue, token("not-sampled")])
        rows = [paper(1, venue=venue), paper(2, venue=venue), paper(3),
                paper(4, venue=venue, literal=False), paper(5, venue="")]
        kept, info = self.apply(rows)
        self.assertEqual(kept, rows[:3])
        self.assertEqual(info["all"], dict(records=5, missing_venue=1, journals=2, largest=3,
                                          histogram={"1": 1, "3": 1}, training_records=3,
                                          training_journals=1, training_record_rate=3/5,
                                          training_journal_rate=1/2))
        self.assertEqual(info["eligible"], dict(records=3, missing_venue=0, journals=2, largest=2,
                                               histogram={"1": 1, "2": 1}, training_records=2,
                                               training_journals=1, training_record_rate=2/3,
                                               training_journal_rate=1/2))

    def test_empty_denominators_and_no_coalescing_absent_aliases(self):
        kept, info = self.apply([])
        self.assertEqual((kept, info["components"], info["flow"]), ([], {}, {}))
        self.assertEqual(info["eligible"]["histogram"], {})
        self.assertIsNone(info["all"]["training_journal_rate"])
        self.assertIsNone(info["eligible"]["training_record_rate"])
        _, info = self.apply([paper(1, title=""), paper(2, title="")])
        self.assertEqual(info["components"], {"missing_title": 2})

    def test_duplicate_ids_and_invalid_projections_fail_closed(self):
        with self.assertRaises(ValueError):
            self.apply([paper(1), paper(1)])
        for changes in (dict(title="not hashed"), dict(doi="bad"), dict(venue="bad"),
                        dict(indexed="2022-02-30"), dict(date="20220207"), dict(electronic=None),
                        dict(ambiguous=0), dict(literal=1), dict(elife="false"),
                        dict(tokens=[]), dict(number="PPR2"), dict(links=["unknown"])):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.apply([paper(1, **changes)])


if __name__ == "__main__":
    unittest.main()
