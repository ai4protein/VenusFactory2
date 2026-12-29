"""Isolated fixture with disjoint dates and a late publication alias."""
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

import handoff_collect as collect
from handoff_collect import projection as project, slots
import access_xml
from identity import key
from test_markup import example
from test_series import fixture
from transport import lines, pack, write


def sample():
    roster, xml = fixture()
    for i, row in roster.records.items():
        row.update(ascii=key("ascii" + str(i)), t=key("title" + str(i)),
                   cluster="A" if i < 3 else "B", in_metadata=i < 3, withheld=False)
    return slots.Schedule(roster.records, roster.groups), xml


class ArticleSchedule(unittest.TestCase):
    def test_priority_and_caps(self):
        a, b = slots.select([set("abcdefg"), set("bcdefghij")], (3, 4))
        self.assertEqual(a[0], "a")
        self.assertEqual((len(a), len(b)), (3, 4))
        self.assertFalse(set(a) & set(b))
        a0 = slots.select([set("ba"), set("fedc")])
        self.assertEqual(slots.select([set("ab"), set("cdef")]), a0)
        self.assertFalse(set(a0[0]) & set(a0[1]))

    def test_date_diversity_before_duplicates(self):
        rows = [{"i": str(i), "date": "day"} for i in range(26)] + [{"i": "27", "date": "later"}]
        choice = slots.candidates(rows)
        self.assertEqual(choice, slots.candidates(rows[::-1]))
        self.assertEqual(len(choice), 10)
        self.assertEqual({r["date"] for r in choice[:2]}, {"day", "later"})
        with self.assertRaises(ValueError):
            slots.candidates(rows[:-1])

    def test_schedule_order_and_minimum(self):
        roster, _ = sample()
        rows = list(roster.articles.values())
        a = slots.build(rows, (1, 1))
        self.assertEqual(a, slots.build(rows[::-1], (1, 1)))
        self.assertEqual(a.public()["metadata_only"], [0])
        with self.assertRaises(ValueError):
            slots.build(rows)
        with self.assertRaises(ValueError):
            slots.build([*rows[:-1], dict(rows[-1], withheld=True)], (1, 1))

    def test_raw_aliases_have_two_comparable_forms(self):
        labels = project.tagset("Town Map", ["doi:10.0000/Atlas"], ["0012"])
        expected = {"d" + key("10.0000/atlas"), "r" + key("doi/10.0000/atlas"),
                    "t" + key("town map"), "r" + key("title/town map"),
                    "r" + key("med/12"), "r" + key("med/0012")}
        self.assertLessEqual(expected, labels)
        self.assertNotIn("r" + key("doi/" + key("10.0000/atlas")), labels)


class Collection(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        root = Path(stack.enter_context(TemporaryDirectory()))
        stack.enter_context(patch.multiple(project, PRIVATE=root, DESIGN=root / "designs",
                                            SEALS=root / "seals"))
        stack.enter_context(patch.multiple(collect, ROOT=root, PRIVATE=root, LOCK=root / "articles.lock",
                                            OUTPUT=root / "articles.json", BATCH=3, sources=lambda: {}))
        stack.enter_context(patch.object(access_xml, "SPACE", 0.02))
        stack.enter_context(patch.object(collect.open_data, "SPACE", 0.02))
        actual_read = Path.read_bytes

        def safe_read(path):
            self.assertNotEqual(path.parent, project.SEALS, "position file opened during collection")
            return actual_read(path)

        stack.enter_context(patch.object(Path, "read_bytes", safe_read))

    def test_roundtrip_resume_and_damaged_design(self):
        roster, xml = sample()
        manifest = {"method": {}, "plan": roster.public()}
        write(collect.LOCK, manifest)
        calls = []

        def fetch(p):
            calls.append(p)
            return xml[p]

        collect.acquire(roster, manifest, fetch)
        with patch.object(collect.open_data, "download", side_effect=AssertionError("no network")):
            collect.acquire(roster, manifest, fetch)
        self.assertEqual(Counter(calls), Counter(xml.keys()))
        summary, done = collect.public(manifest, (1, 1))
        self.assertEqual(summary["counts"], {"doi": 1, "saved": 4})
        collect.private(done)
        for i in range(1, 5):
            block = project.identity_block(i, done[i])
            self.assertNotIn("matrix", block)
            self.assertIn("r" + key("med/" + str(600 + i)), block["source_tags"])
            self.assertEqual(len(block["target_tags"]), 12)
            self.assertNotIn(b"Fictional", pack(block))
        file, _ = project.paths(1)
        file.write_bytes(b"[]")
        with self.assertRaises(ValueError):
            collect.private(done)
        with self.assertRaises(ValueError):
            collect.acquire(roster, manifest, fetch)

    def test_insufficient_contexts_still_contribute_identity_tags(self):
        root, row = example(12)
        row.update(t=key("title"), ascii=key("ascii"))
        sec = root.find("body/sec")
        for p in sec.findall("p")[7:]:
            sec.remove(p)
        raw = ET.tostring(root)
        project.DESIGN.mkdir()
        project.SEALS.mkdir()
        source = project.Source(lambda article: raw)
        data = source.fetch(row["c"])
        args = access_xml.extract(data, row)
        receipt = dict(source.project(7, row, *args), slot=7)
        self.assertEqual(receipt["reason"], "identities")
        self.assertNotIn("seal", receipt)
        block = project.identity_block(7, receipt)
        self.assertEqual((len(block["target_tags"]), len(block["reference_tags"])), (7, 12))
        self.assertTrue(block["authors"] and block["issn"])
        self.assertFalse(project.paths(7)[1].exists())

    def test_ledger_may_not_substitute_a_request(self):
        roster, xml = sample()
        manifest = {"method": {}, "plan": roster.public()}
        write(collect.LOCK, manifest)
        collect.acquire(roster, manifest, xml.__getitem__)
        with self.assertRaises(ValueError):
            collect.public({"method": {}, "plan": dict(roster.public(), requests="wrong")}, (1, 1))
        file, _ = next(collect.ranges(len(xml)))
        raw = lines(file)
        file.write_bytes(b"".join(pack(v) for v in raw + raw))
        with self.assertRaises(ValueError):
            collect.public(manifest, (1, 1))


if __name__ == "__main__":
    unittest.main()
