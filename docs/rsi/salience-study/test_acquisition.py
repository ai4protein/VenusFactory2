"""Offline acquisition checks using fabricated XML and a temporary, label-free cache."""
import calendar
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

import census
import independent
import records
import screen


def hashed(value):
    return sha256(value.encode()).hexdigest()


def heading(ui, text, flag="N", qualifiers=(), extra=""):
    def attr(v):
        return "" if v is None else f' MajorTopicYN="{v}"'
    desc = f'<DescriptorName UI="{ui}"{attr(flag)} {extra}>{text}</DescriptorName>'
    detail = "".join(f"<QualifierName{attr(v)}>item</QualifierName>" for v in qualifiers)
    return f"<MeshHeading>{desc}{detail}</MeshHeading>"


DEFAULT = heading("alpha", "Protein") + heading("beta", "Example")


def article(pid, year, title=None, headings=DEFAULT, journal="demo"):
    title = title if title is not None else f"Protein example {pid}"
    return f"""<PubmedArticle>
      <MedlineCitation IndexingMethod="Manual">
        <PMID>{pid}</PMID><DateCompleted><Year>{year}</Year></DateCompleted>
        <Article><ArticleTitle>{title}</ArticleTitle></Article>
        <MedlineJournalInfo><NlmUniqueID>{journal}</NlmUniqueID></MedlineJournalInfo>
        <MeshHeadingList>{headings}</MeshHeadingList>
      </MedlineCitation>
    </PubmedArticle>"""


def row(pid, year, **fields):
    data, _ = records.record(ET.fromstring(article(pid, year)))
    return {**data, **fields}


class ProjectionTests(unittest.TestCase):
    def test_qualifiers_repeated_descriptors_and_ignored_headings(self):
        items = (heading("a", "Protein", qualifiers=("N", "Y"))
                 + heading("b", "Example", "Y")
                 + heading("a", "Protein") + heading("b", "Example")
                 + heading("c", "Sample", qualifiers=("N",))
                 + heading("d", "Skip", None, extra='Type="Geographic"')
                 + heading("e", "Skip", None, extra='AutoHM="Y"'))
        data, outcomes = records.record(ET.fromstring(article("1", 2011, headings=items)))
        self.assertTrue(data["complete"])
        observed = dict(zip((t[0] for t in data["topics"]), outcomes, strict=True))
        self.assertEqual(observed, {hashed("a"): [True, False], hashed("b"): [True, True],
                                    hashed("c"): [False, False]})
        self.assertEqual(screen.protein_keys(data), [hashed("a")])
        self.assertEqual(len(data["topics"]), 3)
        self.assertNotIn("MajorTopicYN", json.dumps(data))

    def test_absent_or_invalid_flag_has_no_outcome(self):
        for flag, qualifiers in [(None, ("Y",)), ("Y", (None,)), ("N", ("X",)), ("", ())]:
            with self.subTest(flag=flag, qualifiers=qualifiers):
                items = DEFAULT + heading("other", "Item", flag, qualifiers)
                data, labels = records.record(ET.fromstring(article("2", 2011, headings=items)))
                self.assertFalse(data["complete"])
                self.assertIsNone(labels)
                counts = screen.counts({2011: [data]})
                self.assertEqual(screen.choose(data, 2011, (set(), set()), counts), "headings")

    def test_inline_title_and_doi_canonicalization(self):
        node = ET.fromstring(article("3", 2016, "ＰＲＯ<i>TEINS</i>_example!"))
        ids = ET.SubElement(ET.SubElement(node, "PubmedData"), "ArticleIdList")
        for value in (" HTTP://DX.DOI.ORG/10.0/ABC ", "doi: 10.0/abc", "https://doi.org/10.0/TWO"):
            ET.SubElement(ids, "ArticleId", IdType="doi").text = value
        ET.SubElement(node.find("MedlineCitation/Article"), "ELocationID", EIdType="doi").text = "10.0/abc"
        data, _ = records.record(node)
        self.assertEqual(data["title"], hashed("proteins example"))
        self.assertTrue(data["protein"])
        self.assertEqual(data["doi"], sorted(map(hashed, ("10.0/abc", "10.0/two"))))
        other, _ = records.record(ET.fromstring(article("4", 2016, "proteinlike")))
        self.assertFalse(other["protein"])
        self.assertEqual(records.measure("protein example", "protein"), [1, 1, 1, 1, 5, 5, 1, 1])

    def test_projection_requires_exact_membership_and_restores_order(self):
        def project(*ids):
            xml = "".join(article(pid, 2011) for pid in ids)
            return records.project(f"<PubmedArticleSet>{xml}</PubmedArticleSet>".encode(), ["2", "1"])
        rows, outcomes = project("1", "2")
        self.assertEqual([item["id"] for item in rows], ["2", "1"])
        self.assertEqual(len(outcomes), 2)
        for ids in (("1",), ("1", "2", "2"), ("1", "3"), ("1", "2", "3")):
            with self.assertRaises(ValueError):
                project(*ids)


class InventoryTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.prior = ({"99"}, {bytes.fromhex(hashed("protein example 88"))})
        for module in (census, records, screen):
            self.enterContext(patch.object(module, "CACHE", self.base))
        self.enterContext(patch.object(screen.history, "history", return_value=self.prior))
        self.enterContext(patch.object(screen.history, "fingerprint", return_value={"fixture": 1}))
        self.enterContext(patch.object(census.source, "fetch", side_effect=AssertionError("network")))
        for name in ("receipts", "inputs"):
            (self.base / name).mkdir()
        self.write("history.json", {"fixture": 1})

    def write(self, name, data):
        raw = (json.dumps(data, separators=(",", ":"), sort_keys=True) + "\n").encode()
        (self.base / name).write_bytes(raw)
        return sha256(raw).hexdigest()

    def cache(self, first, second):
        log = [{"failure": "simulated"}]
        for year, rows in [(2011, first), (2016, second)]:
            ids = sorted((r["id"] for r in rows), key=int)
            self.write(f"{year}-ids.json", ids)
            for month in range(13):
                batch = ids if month == 1 else ids[:1] if month == 2 else []
                end = calendar.monthrange(year, month)[1] if month else 0
                when = f"{year}/{month:02d}/01:{year}/{month:02d}/{end}" if month else str(year)
                record = dict(period=when, total=len(batch) if month else len(ids), ids=batch)
                log.append({"projected": self.write(f"{year}-{month:02}.json", record)})
            manifest = {}
            for offset in range(0, len(rows), 180):
                name = f"{year}-{offset//180:04}.json"
                digest = self.write("inputs/" + name, rows[offset:offset+180])
                receipt = dict(inputs=digest, projected=hashed("fixture " + name))
                manifest[name] = self.write("receipts/" + name, receipt)
                log.append({"projected": receipt["projected"]})
            self.write(f"{year}-pages.json", manifest)
        (self.base / "metadata.jsonl").write_text("".join(json.dumps(x)+"\n" for x in log),
                                                   encoding="utf8")

    def test_eligibility_across_raw_years_and_missing_journal(self):
        first = [row("1", 2011), row("2", 2011), row("3", 2011), row("4", 2013),
                 row("5", 2011, doi=sorted(map(hashed, ("first", "shared")))),
                 row("6", 2011, journal=""), row("7", 2014), row("8", 2011, complete=False),
                 row("9", 2011, topics=row("9", 2011)["topics"][:1]),
                 row("88", 2011), row("99", 2011, title=hashed("historical collision"))]
        second = [row("2", 2016, title=hashed("changed title")),
                  row("11", 2016, manual=False, title=first[2]["title"]),
                  row("12", 2016, doi=[hashed("shared")], complete=False),
                  row("13", 2016, title=hashed("historical collision")),
                  row("14", 2018, doi=sorted(map(hashed, ("a", "b")))), row("15", 2015)]
        self.cache(first, second)
        expected = {2011: {"1", "4"}, 2016: {"14"}}
        self.assertEqual(independent.check(*self.prior, self.base), expected)
        report, kept = screen.gather()
        self.assertEqual({y: {r["id"] for r in rows} for y, rows in kept.items()}, expected)
        self.assertEqual(report["years"][2011]["flow"], dict(
            included=2, other_year=1, repeated_title=1, repeated_doi=1, journal=1,
            completion=1, headings=2, history_title=1, history_id=1))
        self.assertEqual(report["years"][2016]["flow"], dict(
            included=1, other_year=1, repeated_title=2, repeated_doi=1, completion=1))
        self.assertEqual(report["overlap"], dict(journals=1, headings=2, protein_headings=1))
        self.assertEqual((report["successes"], report["failed"]), (28, 1))
        self.assertFalse((self.base / "sealed").exists())

    def test_two_pages_and_tamper_detection(self):
        self.cache([row(str(i), 2011) for i in range(200, 381)], [row("1", 2016)])
        report, keep = screen.gather()
        self.assertEqual(keep[2011][-1]["index"], ["2011-0001.json", 0])
        self.assertEqual(report["years"][2011]["assignments"], 362)
        for directory in ("inputs", "receipts"):
            path = self.base / directory / "2011-0001.json"
            intact = path.read_bytes()
            path.write_bytes(intact + b" ")
            with self.assertRaisesRegex(ValueError, "checksum"):
                independent.check(*self.prior, self.base)
            path.write_bytes(intact)

    def test_reordered_page_cannot_pass_with_valid_checksums(self):
        self.cache([row("20", 2011), row("3", 2011)], [row("1", 2016)])
        with self.assertRaisesRegex(ValueError, "membership or order"):
            independent.check(*self.prior, self.base)

    def test_annual_mismatch(self):
        self.cache([row("2", 2011)], [row("3", 2016)])
        self.write("2011-00.json", dict(total=2, ids=[]))
        with self.assertRaises(ValueError):
            records.check_ids(2011)
        with self.assertRaises(ValueError):
            independent.check(*self.prior, self.base)

    def test_missing_success_receipt(self):
        self.cache([row("2", 2011)], [row("3", 2016)])
        lines = (self.base / "metadata.jsonl").read_bytes().splitlines(keepends=True)
        (self.base / "metadata.jsonl").write_bytes(b"".join(lines[:-1]))
        with self.assertRaisesRegex(ValueError, "metadata receipt"):
            screen.gather()

    def test_multiple_protein_headings_are_not_single_anchors(self):
        items = DEFAULT + heading("other", "Proteins")
        multi, _ = records.record(ET.fromstring(article("2", 2011, headings=items)))
        stats = screen.spread([multi, row("3", 2011)])
        self.assertEqual(stats["protein_headings"], 2)
        self.assertEqual(stats["with_any_protein_heading"], 2)
        self.assertEqual(stats["with_one_protein_heading"], 1)
        self.assertEqual(stats["by_single_protein_heading"]["1"]["articles"], 1)


if __name__ == "__main__":
    unittest.main()
