"""Small artificial identity fixtures. No historical inventory or network."""
import unittest
from unittest.mock import Mock

import expanded_history as h
import index_inputs as i
import screen_index as earlier
from test_article_links import original, med, TITLE


class Reader:
    @staticmethod
    def key(text):
        return i.sha(text.encode("utf8"))

    @staticmethod
    def tags(title, dois, numbers, pmcs=()):
        return ({"t" + Reader.key(title)} | {"r" + Reader.key(v) for v in numbers} |
                {"d" + Reader.key(v) for v in dois} | {"p" + Reader.key(v) for v in pmcs})

    @staticmethod
    def serials(text):
        return [text] if text else []

    @staticmethod
    def doi(text):
        return text.lower()


def paper():
    ref = dict(med(), journalIssn="a", journalTitle="Journal x", pubYear="2001", doi="doi", pmcid="PMC25")
    record = dict(uid="42", title=TITLE, issn="a", essn="b", articleids=[
        dict(idtype="doi", value="DOI"), dict(idtype="pmc", value="PMC25"), dict(idtype="pubmed", value="42")],
        authors=[dict(name="Test K", authtype="Author"), dict(name="Z", authtype="Author")])
    return ref, record


def article(n=0, group="Genia", **extra):
    value = dict(group=group, index=n, origin=f"id-{n}", keys=[f"pub-{n}"], numbers=[str(n + 1)],
                 failure="", venues=["sa", "jb"], people=["x"], year="2001")
    return dict(value, **extra)


def history(**extra):
    return {k: set(extra.get(k, ())) for k in earlier.ORDER[1:]}


class Second(unittest.TestCase):
    def test_success(self):
        source, other = paper()
        keys, ids, result = h.bibliographic(source, other, Reader)
        self.assertEqual(len(keys), 4)
        self.assertEqual(ids, {"42"})
        self.assertEqual(result["check"], "")
        self.assertEqual(len(result["venues"]), 3)
        self.assertEqual(len(result["people"]), 1)

    def test_missing(self):
        ref, _ = paper()
        self.assertEqual(h.bibliographic(ref, {}, Reader)[2]["check"], "no_second")

    def test_changed_index_title(self):
        ref, other = paper()
        other.update(title=TITLE + " second")
        self.assertEqual(h.bibliographic(ref, other, Reader)[2]["check"], "second_title")

    def test_conflicting(self):
        for k, v in (("pubmed", "123"), ("doi", "new"), ("pmc", "PMC12")):
            ref, other = paper()
            other["articleids"].append(dict(idtype=k, value=v))
            self.assertEqual(h.bibliographic(ref, other, Reader)[2]["check"], "second_identifier")

    def test_missing_venue_or_year(self):
        ref, other = paper()
        for field, status in (("journalTitle", "journal"), ("pubYear", "year")):
            with self.subTest(field):
                test = dict(ref, **{field: ""})
                self.assertEqual(h.bibliographic(test, other, Reader)[2]["check"], status)

    def test_linked(self):
        r, reference = paper()
        source = dict(row=dict(original(), origin="old"), reason="linked", variants=[r])
        result = h.collect([source], {"42": reference}, Reader)[0]
        self.assertEqual(result["failure"], "")
        self.assertEqual(result["numbers"], ["42"])

    def test_no_number(self):
        row = dict(row=dict(original(), origin="old"), reason="not_indexed", variants=[])
        item = h.collect([row], {}, Reader)[0]
        self.assertEqual(item["failure"], "not_indexed")
        self.assertEqual(len(item["keys"]), 1)
        self.assertEqual(item["numbers"], [])

    def test_distinct_aliases_for_ambiguous(self):
        row = dict(row=dict(original(), origin="old"), reason="ambiguous", variants=[med(), med(number="43")])
        result = h.collect([row], {}, Reader)[0]
        self.assertEqual(result["failure"], "ambiguous")
        self.assertEqual(result["numbers"], ["42", "43"])


class Exclusion(unittest.TestCase):
    def test_unresolved_record_removes_twin(self):
        rows = [article(), article(1, group="ProGene", keys=["pub-0"], failure="title")]
        result = h.screen(rows, history(), set())
        self.assertEqual([r["reason"] for r in result], ["duplicate", "title"])
        self.assertEqual(result[1]["reasons"], ["title", "duplicate"])

    def test_legacy_number_repeated(self):
        out = h.screen([article(), article(1, origin="id-0")], history(), set())
        self.assertEqual([r["reason"] for r in out], ["duplicate", "duplicate"])

    def test_subcollection_name(self):
        items = [article(n, group="ProGene", origin="repeated") for n in range(2)]
        out = h.screen(items, history(), set())
        self.assertEqual([r["reason"] for r in out], ["retained"] * 2)

    def test_exclude_all_previous_candidates(self):
        items = [article(n) for n in range(4)]
        prior = history(catalogue=["pub-0", "pub-1"], additional=["pub-0", "pub-2"])
        out = h.screen(items, prior, {"pub-0"})
        self.assertEqual([r["reason"] for r in out],
                         ["previous_intake", "catalogue", "additional", "retained"])
        group = h.flow(out)["pooled"]
        self.assertEqual(group["hits"]["catalogue"], 2)
        self.assertEqual(group["hits"]["additional"], 2)
        self.assertEqual(group["multiple"], 1)
        self.assertEqual(group["journal_titles"], 1)
        self.assertEqual(group["decades"], {"2000": 1})

    def test_no_missing_layer(self):
        self.assertRaises(ValueError, h.screen, [article()], {}, set())

    def test_missing_or_duplicate(self):
        for rows in ([article(), article()], [article(keys=[])], [article(keys=["a", "a"])],
                     [article(failure="unclassified")]):
            self.assertRaises(ValueError, h.screen, rows, history(), set())

    def test_full_union_on_partial_identity(self):
        items = [article(numbers=[]), article(1, numbers=["42", "43"])]
        before = earlier.observed
        try:
            earlier.observed = m = Mock(return_value=(None, None))
            h.history(items, 0, 1)
            queries = m.call_args.args[2]
        finally:
            earlier.observed = before
        self.assertEqual({k for r in queries for k in r["keys"]}, {"pub-0", "pub-1"})
        self.assertEqual({r["number"] for r in queries}, {"42", "43"})

    def test_flow_double_count(self):
        rows = [dict(article(), reasons=[], reason="retained") for _ in range(2)]
        self.assertRaises(ValueError, h.flow, rows)


if __name__ == "__main__":
    unittest.main()
