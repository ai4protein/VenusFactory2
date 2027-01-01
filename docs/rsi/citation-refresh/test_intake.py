from __future__ import annotations

from copy import deepcopy
import csv
from datetime import date, timedelta
from io import StringIO
from pathlib import Path
import random
import tempfile
from unittest import TestCase

import version_check as c
import versions as v


def tags(title, dois, ids):
    if ids:
        raise ValueError("Unexpected article identifier")
    keys = {"d" + v.digest(d.encode("ascii")) for d in dois}
    if title:
        keys.add("a" + v.digest(title.lower().encode("latin-1")))
    return keys


def make(index=7, number=1, offset=1, title=None, author=None, linked=None):
    day = date(2017, 1, 1) + timedelta(days=offset)
    return (b"10.1101/%d" % index, title or b"Protein title example with number %d" % index,
            b"Test, One; Test, Two", author or b"Contact %d" % index, b"",
            day.strftime("%m/%d/%Y").encode(), str(number).encode(), b"", b"", b"", b"", linked or b"")


def records(*lines):
    typed = sorted(map(v.Version.from_row, lines), key=lambda r: r.version)
    result = v.represent(typed, tags)
    if result != c.record(lines, tags):
        raise ValueError("Difference between readers")
    return result


def eligibility(items, past=None):
    previous = past or {}
    left, flow = v.eligible(items, previous)
    plan, report = v.assign(left)
    c.verify(items, previous, plan, flow, report)
    return plan, flow, report


def table(*lines):
    stream = StringIO(newline="")
    writer = csv.writer(stream)
    for row in (v.COLUMNS, *lines):
        writer.writerow([b.decode("latin-1") for b in row])
    return stream.getvalue().encode("latin-1")


class Format(TestCase):
    def test_quoted_fields_and_unknown_bytes(self):
        seed = random.Random(27)
        example = b'One, "term"\r\n \x91\xff'
        fields = [example, b"", b'""', b"\r", b"\n", b"\r\n"]
        fields.extend(seed.randbytes(21) for _ in range(110))
        rows = [make(k, title=b"Test" + x) for k, x in enumerate(fields)]
        for value in fields:
            self.assertEqual(tuple(v.tokens(value)), c.pieces(value))
        for raw in (table(*rows), table(*rows)[:-2]):
            self.assertEqual(list(c.rows(raw)), rows)
            self.assertEqual(list(v.columns(raw)), rows)
        self.assertEqual(v.tokens(b"AB\xff\x90c9|Do"), [b"ab", b"\xff\x90", b"c9", b"do"])

    def test_header_and_delimiter(self):
        invalid = [table() + b'text,"missing quote', table() + b"a,b\n", table().replace(b"title", b"name")]
        for raw in invalid:
            for reader in (v.columns, c.rows):
                with self.assertRaises((ValueError, csv.Error)):
                    list(reader(raw))
        with self.assertRaisesRegex(ValueError, "CSV disagreement"):
            c.regroup(table(make()), [make(12)])

    def test_invalid_key_and_date(self):
        for i, bad in [(0, b"../folder"), (5, b"4/31/2016"), (6, b"-2"), (11, b"url/external")]:
            fields = list(make())
            fields[i] = bad
            with self.assertRaises(ValueError):
                v.Version.from_row(fields)

    def test_immutable_archive(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder).resolve() / "data.json"
            blob = v.pack(dict(value=2))
            pin = v.publish(path, blob, True)
            self.assertEqual(v.fetch(path, pin), {"value": 2})
            self.assertEqual(v.publish(path, blob, False), pin)
            with self.assertRaises(FileExistsError):
                v.publish(path, b"overwrite", True)
            with self.assertRaises(ValueError):
                v.publish(path, b"change", False)
            with self.assertRaises(ValueError):
                v.fetch(path, "0"*64)


class Eligibility(TestCase):
    def test_missing_versions_and_dates(self):
        for bad in ((make(),), (make(), make(number=1)), (make(), make(number=3))):
            self.assertIn("versions", records(*bad)["problems"])
        for start, end in ((100, 1), (0, 900), (1, 1400)):
            self.assertIn("dates", records(make(offset=start), make(number=2, offset=end))["problems"])
        self.assertFalse(records(make(number=2), make())["problems"])
        self.assertIn("fields", records(make(author=b" "), make(number=2))["problems"])

    def test_only_first_title_defines_topic(self):
        no = b"No match here in this title proteina"
        self.assertIn("topic", records(make(title=no), make(number=2))["problems"])
        self.assertEqual(set(v.TOPIC), c.TERMS)
        for word in c.TERMS:
            row = records(make(title=b"one two three " + word.upper()), make(number=2, title=no))
            self.assertFalse(row["problems"])
            self.assertEqual(row["protein"], word in (b"protein", b"proteins"))
        self.assertIn("notice", records(make(), make(number=2), make(number=3, title=b"Withdrawn"))["problems"])

    def test_aliases_on_other_versions_and_prior_works(self):
        a = records(make(1), make(1, 2), make(1, 3, title=b"Shared title"))
        b = records(make(2), make(2, 2, title=b"Shared title"))
        d = records(make(3), make(3, 2, linked=b"10.1234/earlier"))
        bad = tags("", ["10.1234/earlier"], ())
        _, flow, status = eligibility([a, b, d], {"old": bad})
        self.assertEqual(flow["first"]["duplicate"], 2)
        self.assertEqual(flow["first"]["history"], 1)
        self.assertEqual(status["total"], 0)
        self.assertFalse(status["sufficient"])

    def test_prior_removal_precedes_correspondent_limit(self):
        a = records(make(1), make(1, 2))
        b = records(make(2, author=b"CONTACT---1"), make(2, 2, offset=9))
        self.assertEqual(eligibility([b, a])[1]["first"]["correspondent"], 1)
        roster, _, report = eligibility([a, b], {"earlier": set(a["keys"])})
        self.assertEqual(report["total"], 1)
        self.assertEqual(roster["fit"], [b["key"]])

    def test_date_cuts_and_balanced_panels(self):
        items = [records(make(i), make(i, 2, offset=i//3 + 1)) for i in range(1351)]
        plan, flow, report = eligibility(items)
        self.assertTrue(report["sufficient"])
        self.assertLessEqual(abs(len(plan["title"]) - len(plan["byline"])), 1)
        keys = {row["key"]: row["day"] for row in items}
        sections = list(plan.values())[:5] + [plan["title"] + plan["byline"]]
        for before, following in zip(sections, sections[1:]):
            self.assertLess(max(keys[k] for k in before), min(keys[k] for k in following))
        random.Random(9).shuffle(items)
        self.assertEqual(eligibility(items), (plan, flow, report))
        altered = deepcopy(plan)
        altered["title"][0] = altered["byline"][0]
        with self.assertRaisesRegex(ValueError, "Order changed"):
            c.verify(items, {}, altered, flow, report)

    def test_one_day_is_never_split_to_rescue_a_shortfall(self):
        items = [records(make(i), make(i, 2)) for i in range(301)]
        plan, _, report = eligibility(items)
        self.assertEqual(len(plan["fit"]), 301)
        self.assertEqual(len(report["unmet"]), 6)
        self.assertFalse(report["sufficient"])
