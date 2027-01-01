from dataclasses import replace
from datetime import date, timedelta
from hashlib import sha256
import random
from unittest import TestCase

import access_records as s
import verify_journals as independent


def tags(title, dois, numbers, pmcs=()):
    def key(kind, value):
        return kind+sha256(value.lower().encode()).hexdigest()
    out = {key("t", title)} if title else set()
    for prefix, values in (("d", dois), ("r", numbers), ("p", pmcs)):
        out.update(key(prefix, value) for value in values)
    return out


def example(i, clean=str.strip, **changes):
    record = dict(source="MED", id=str(i), title=f"Protein record {i}", doi=f"x/{i}",
                  pmcid="PMC"+str(i), journalTitle="Example Series", journalIssn="0028-0836; 1476-4687",
                  authorString="R Test, A Writer", firstPublicationDate="2024-02-29",
                  pubType="Journal Article; Research", inEPMC="N", hasSuppl="Y")
    record["pmid"] = str(i)
    record.update(changes)
    period = ("2024-02-21", "2024-02-29")
    entry = s.project(record, period, clean, tags)
    independent.compare(entry, period, record, clean, tags)
    return entry


def earlier():
    return {k: set() for k in ["probe", "calendar", "preprints", *[str(i) for i in range(14)]]}


def check(rows, past=None):
    hist = past if past is not None else earlier()
    sets, reasons, flow = s.classify(rows, hist)
    if independent.recount(rows, hist, reasons, flow) != sets:
        raise ValueError("journal disagreement")
    return sets, flow


class ModuleBoundaries(TestCase):
    def test_legacy_readers_do_not_share_module_names(self):
        from pathlib import Path
        import access_admission as access
        root = Path(__file__).resolve().parent
        self.assertEqual(access.HERE, root)
        self.assertIs(access.screen, s)
        self.assertIs(access.other, independent)
        own = {f.name for f in root.glob("*.py") if not f.name.startswith("test_")}
        older = {f.name for f in root.parent.glob("*/*.py") if f.parent != root}
        self.assertFalse(own.intersection(older))


class Records(TestCase):
    def test_two_flag_values_leave_no_trace(self):
        old = example(202)
        self.assertEqual(old.flags, ())
        self.assertEqual(old, example(202, inEPMC="Y", hasSuppl="N"))
        self.assertEqual(len(old.people), 2)
        self.assertEqual(example(202, hasSuppl="unknown").flags, ("flags",))

    def test_normalization_and_serial_checks(self):
        self.assertEqual(s.identifiers("0028-0836; 14764687"), {"i00280836", "i14764687"})
        self.assertEqual(s.identifiers("2434-561x"), {"i2434561X"})
        self.assertFalse(s.identifiers("0000-0000, 0028-0837, A00280836, 0028-08360"))
        x = example(3, journalTitle="ＥＸＡＭＰＬＥ — SÉRIES")
        y = example(3, journalTitle="Example.Se\u0301ries")
        self.assertEqual(x.venues, y.venues)
        self.assertEqual(example(7, journalIssn="bad").flags, ("journal",))

    def test_identity_and_date(self):
        for value in ("2024-02-30", "2024-03-01", "", "1"):
            self.assertIn("date", example(31, firstPublicationDate=value).flags)
        self.assertIn("identity", example(31, pmid="123").flags)
        self.assertIn("identity", example(31, fullTextIdList={"fullTextId": ["PMC32"]}).flags)
        self.assertIn("identity", example(31, pmcid="bad").flags)
        self.assertEqual(example(31, pmcid="", doi="").flags, ())

    def test_notices_and_topics(self):
        self.assertIn("notice", example(6, title="A RETRACTION of Protein work").flags)
        self.assertIn("notice", example(6, pubType="Journal Article; Published Erratum").flags)
        self.assertIn("topic", example(6, title="Proteinase").flags)
        self.assertEqual(example(6, title="Other (proteins)").flags, ())
        self.assertIn("byline", example(6, authorString="").flags)
        self.assertIn("article", example(6, pubType="note").flags)

    def test_article_duplicates_and_past(self):
        items = [example(i) for i in range(1, 6)]
        items += [example(7, doi="X/1"), example(8, title="Protein record 2")]
        old = earlier()
        for label, row in zip(("probe", "calendar", "preprints"), items[2:5], strict=True):
            old[label].update(row.keys)
        groups, flow = check(items, old)
        self.assertFalse(groups)
        self.assertEqual(flow["first"]["duplicate"], 4)
        for field in ("probe", "calendar", "preprints"):
            self.assertEqual(flow["first"][field], 1)

    def test_an_excluded_paper_still_links_journals(self):
        items = [example(1, journalTitle="First", journalIssn="00280836"),
                 example(2, journalTitle="Second", journalIssn="14764687"),
                 example(3, title="No match", journalTitle="Bridge")]
        groups, flow = check(items)
        self.assertEqual(len(groups), 1)
        self.assertEqual(flow["first"]["eligible"], 2)
        self.assertEqual(flow["journal_components"], 1)

    def test_perturbations(self):
        sample = random.Random(821)
        alphabet = "12345aＡαé中,;./ Xé\u0301\u2014"
        for j in range(1, 70):
            suffix = "".join(sample.choices(alphabet, k=29))
            example(j, title=suffix+" proteins", journalTitle=suffix, authorString=suffix)


def articles(n, each=9):
    table = {}
    for journal in range(n):
        tag = f"i{journal:08d}"
        table[tag] = []
        for d in range(each):
            key = str(100000+journal*100+d)
            when = str(date(2023, 3, 1)+timedelta(days=d))
            table[tag].append(s.Entry(key, (key,), when, frozenset({key}), frozenset({tag}),
                                      frozenset({"author"+key}), ()))
    return table


def assignment(data, missing=frozenset()):
    left, right = s.separate(data)
    if (left, right) != independent.split(data):
        raise ValueError("task membership")
    ids = {r.number for g in right-missing for r in data[g]}
    result, status = s.assign(data, left, right, ids)
    saved, overlap = s.export(result)
    independent.reconstruct(data, ids, saved, status, overlap)
    return saved, status, overlap


class Assignment(TestCase):
    def test_fractional_cuts(self):
        for count in (0, 1, 3, 7, 24, 36, 40, 91, 127, 231, 500):
            with self.subTest(count=count):
                records = articles(count)
                plan, stats, _ = assignment(records)
                self.assertEqual(stats["journals"], count)
                self.assertEqual(stats["articles"], 8*count)
                self.assertEqual(stats["reserved"], (count+3)//4)
                self.assertEqual(sum(len(values) for values in plan.values()), count)
                if count == 500:
                    self.assertTrue(stats["sufficient"])

    def test_disjoint_order_and_no_refill(self):
        records = articles(48)
        left, right = s.separate(records)
        one, before, _ = assignment(records)
        two, after, _ = assignment(records, set(sorted(right)[:5]))
        self.assertEqual(two["text"], one["text"])
        self.assertEqual(after["journals"], before["journals"]-5)
        self.assertEqual(after["short_after_condition"], 5)
        self.assertFalse(left & right)
        journal = sorted(left)[0]
        with self.assertRaises(ValueError):
            s.assign(records, left, right, {records[journal][0].number})

    def test_tied_days(self):
        synthetic = articles(2, 8)
        key = min(synthetic)
        orders = synthetic[key]
        orders[1] = replace(orders[1], day=orders[0].day)
        self.assertEqual(assignment(synthetic)[1]["short"], 1)
        with self.assertRaises(ValueError):
            s.panel(orders)

    def test_order_invariance_and_overlap(self):
        data = articles(105, 17)
        for key, records in data.items():
            data[key] = [replace(r, people=frozenset({"example"})) for r in records]
        a = assignment(data)
        b = assignment({k: list(reversed(v)) for k, v in reversed(data.items())})
        self.assertEqual(a, b)
        for role in ("text", "supplements"):
            self.assertEqual(a[2][role]["no_match"], 0)
            self.assertEqual(a[2][role]["linked_to_development"], len(a[0][role]))
