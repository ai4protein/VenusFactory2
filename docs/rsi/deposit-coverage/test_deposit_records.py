"""Offline screens, transitive alias checks and frozen role boundaries."""
from dataclasses import replace
from types import SimpleNamespace
import unittest

import deposit_sample as testbed
from deposit_sample import rules, check, source


def tags(title, dois, ids, pmcs=()):
    return ({"t/"+title.strip().casefold()} if title.strip() else set()) | {"d/"+v.casefold() for v in dois}


def item(i=1, **change):
    values = {"DOI": f"10.0032/Example{i}", "title": [f"A protein <i>record</i> {i}"],
              "member": "77", "container-title": ["Journal Z"], "ISSN": ["0028-0836"],
              "published": {"date-parts": [[2026, 1, i]]}, "type": "journal-article",
              "author": [{"given": "Jane Élise", "family": f"Reader{i}"}, {"name": f"Group {i}"}]}
    return {**values, **change}


def project(value):
    options = (("2026-01-01", "2026-01-31"), source.text_fields.clean, tags)
    x = rules.projection(value, *options)
    check.inspect(x, options[0], value, options[1], tags)
    return x


def archive():
    return {**{str(i): set() for i in range(17)}, "med_articles": set(), "probes": set()}


def population(n, length=8):
    base = project(item())
    return [replace(base, number=f"10.0032/{k}.{j}", day=f"2026-02-{j+1:02}",
                    keys=frozenset({f"t/{k}.{j}"}), venues=frozenset({f"j{k}"}),
                    people=frozenset({f"p{k}.{j}"}), member=str(1+k%23))
            for k in range(n) for j in range(length)]


class Assignment(unittest.TestCase):
    def test_omit_target(self):
        class Guard(dict):
            def get(self, key, default=None):
                if key == "link":
                    raise AssertionError
                return super().get(key, default)

            def __getitem__(self, key):
                if key == "link":
                    raise AssertionError
                return super().__getitem__(key)
        x = project(Guard(item()))
        self.assertFalse(x.flags)
        self.assertEqual(x, project(item(link=[{"invalid": True}])))
        self.assertEqual(x, project(item(link=42)))
        self.assertIn("i00280836", x.venues)
        self.assertTrue(x.initials.difference(x.people))
        self.assertRaises(ValueError, check.inspect, replace(x, day=""), ("2026-01-01", "2026-01-31"),
                          item(), source.text_fields.clean, tags)

    def test_dates_and_title(self):
        for data in ([], [[2026]], [[2026, 1]], [[2026, 1, 32]], [[2026, True, 1]],
                     [[2026, 2, 5]], [[2026, 1, 1], [2026, 1, 4]]):
            self.assertIn("date", project(item(published={"date-parts": data})).flags)
        self.assertIn("notice", project(item(title=["Proteins", "A correction"])).flags)
        self.assertIn("topic", project(item(title=["Proteinase", "protein"])).flags)
        self.assertFalse(project(item(title=["ＰＲＯＴＥＩＮ"], author=[{"name": "A, B"}])).flags)
        for parameter, reason in [({"DOI": "10.123/test"}, "identity"), ({"member": "01"}, "member"),
                                  ({"ISSN": ["0028-0835"]}, "journal"), ({"author": [{}]}, "byline")]:
            self.assertIn(reason, project(item(**parameter)).flags)

    def test_earlier_aliases_and_bridge(self):
        rows = population(2)
        rows[1] = replace(rows[1], flags=("date",), venues=frozenset({"j0", "id1"}))
        old = [SimpleNamespace(venues={"id1", "id2"})]
        history = archive()
        for k in ("probes", "med_articles", "0"):
            history[k].update(rows[0].keys)
        rows[-1] = replace(rows[-1], member="701")
        _, details = testbed.compare(rows, history, old, {"id2"}, set())
        self.assertEqual(details["flow"]["detected"]["med_journal"], 8)
        self.assertEqual(details["flow"]["first"]["med_journal"], 6)
        self.assertEqual(details["flow"]["first"]["mixed_member"], 8)
        self.assertEqual(details["flow"]["first"]["probes"], 1)
        self.assertEqual(details["flow"]["first"]["eligible"], 0)
        self.assertEqual(details["results"]["missing"], ["fit", "assessment"])

    def test_collisions_dates_and_names(self):
        rows = population(4)
        rows[0] = replace(rows[0], keys=rows[1].keys)
        rows[8] = replace(rows[8], day=rows[9].day)
        rows[16] = replace(rows[16], people=rows[23].people)
        _, details = testbed.compare(rows, archive(), [], set(), set())
        self.assertEqual(details["flow"]["first"]["duplicate"], 2)
        self.assertEqual(details["results"]["short"], 2)
        self.assertEqual(details["results"]["repeated_byline"], 1)
        self.assertEqual(details["results"]["sizes"], {"fit": 0, "assessment": 1})

    def test_minimum_order_and_contact(self):
        rows = population(96, 11)
        first, info = testbed.compare(rows, archive(), [], set(), rows[0].initials)
        second, alternate = testbed.compare(rows[::-1], archive(), [], set(), rows[0].initials)
        self.assertEqual(first, second)
        self.assertEqual(info["results"], alternate["results"])
        result = info["results"]
        self.assertTrue(result["sufficient"])
        self.assertEqual(result["med_overlap"], 64)
        self.assertEqual(result["sizes"], {"fit": 32, "assessment": 64})
        self.assertFalse(testbed.compare(rows[11:], archive(), [], set(), set())[1]["results"]["sufficient"])

    def test_name_match_outside_own_journal(self):
        rows = population(12)
        for i in range(0, len(rows), 8):
            rows[i] = replace(rows[i], people=frozenset({"same_key"}))
        _, info = testbed.compare(rows, archive(), [], set(), set())
        self.assertEqual(info["results"]["fit_overlap"], 8)
        self.assertEqual(info["results"]["neither"], 0)


if __name__ == "__main__":
    unittest.main()
