"""No network or annotation labels. Test failures as well as accepted identities."""
import json
import unittest
from urllib.parse import parse_qs, urlsplit

import article_links as link
import expanded_inputs as a
import index_inputs as i
import public_links as api
import summary_links as other

TITLE = "The first six words in a small sample"


def original(title=TITLE, group="Genia", number=""):
    return dict(title=title, number=number, group=group, index=0, beginning=title + " More material.")


def med(title=TITLE, number="42"):
    return dict(title=title, source="MED", id=number, pmid=number)


def job(name="source", index=0):
    return dict(name=name, url="x", query="q", indexes=[index], group="Genia")


def event(phase, index=1, name="source"):
    return dict(phase=phase, attempt=index, key=name, url=i.sha(b"x"))


def reply(rows):
    return i.pack(dict(request={"queryString": "q"}, hitCount=len(rows), resultList={"result": rows}))


class Archive(unittest.TestCase):
    def test_unreadable_holes(self):
        with a.Regions(((71, b"abc"),)) as view:
            view.seek(71)
            self.assertEqual(view.read(2), b"ab")
            self.assertRaises(ValueError, view.read, 2)
            self.assertEqual(view.tell(), 73)

    def test_absolute_end(self):
        with a.Regions(((a.SIZE - 3, b"abc"),)) as view:
            view.seek(-1, 2)
            self.assertEqual(view.read(), b"c")
            self.assertEqual(view.read(), b"")
            self.assertRaises(ValueError, view.seek, -1)


class Queries(unittest.TestCase):
    def test_identifier_query(self):
        r = original(group="ProGene", number="24")
        value = next(api.planned([r]))
        self.assertIn("EXT_ID:24", value["query"])
        self.assertNotIn(TITLE, value["url"])
        self.assertEqual(value["name"], "ProGene-0000")

    def test_no_oversized_title(self):
        item = original("one two three four five six seven eight nine ten eleven")
        value = next(api.planned([item]))
        self.assertNotIn("eleven", value["query"])
        self.assertEqual(parse_qs(urlsplit(value["url"]).query)["query"], [value["query"]])

    def test_short_not_requested(self):
        self.assertRaises(ValueError, next, api.planned([original("just two")]))

    def test_number_injection(self):
        self.assertRaises(ValueError, next, other.jobs(["123&key"]))
        self.assertRaises(ValueError, next, other.jobs(["1", "1"]))

    def test_exact_query(self):
        data = reply([med()])
        self.assertEqual(api.validate(data, job()), [med()])
        self.assertRaises(ValueError, api.validate, data, dict(job(), query="another"))

    def test_complete(self):
        data = json.loads(reply([med()]))
        data["hitCount"] = 2
        self.assertRaises(ValueError, api.validate, i.pack(data), job())

    def test_foreign_or_duplicate(self):
        self.assertRaises(ValueError, api.validate, reply([dict(med(), source="PMC")]), job())
        self.assertRaises(ValueError, api.validate, reply([med(), med()]), job())

    def test_other_source_must_agree(self):
        task = next(other.jobs(["41", "42"]))
        data = {"uids": ["42"], "42": dict(uid="42", title=TITLE)}
        self.assertEqual(list(other.parse(i.pack(dict(result=data)), task)), ["42"])
        data["42"]["uid"] = "41"
        self.assertRaises(ValueError, other.parse, i.pack(dict(result=data)), task)

    def test_unknown(self):
        task = next(other.jobs(["43"]))
        data = {"uids": ["42"], "42": dict(uid="42")}
        self.assertRaises(ValueError, other.parse, i.pack(dict(result=data)), task)

    def test_deleted(self):
        task = next(other.jobs(["42"]))
        data = {"uids": ["42"], "42": dict(uid="42", error="missing")}
        self.assertEqual(other.parse(i.pack(dict(result=data)), task), {})


class Eligibility(unittest.TestCase):
    def test_legacy_and_pubmed(self):
        item = original()
        self.assertEqual(link.candidate(item, [med(TITLE.upper() + ".")])[0], "linked")
        self.assertEqual(link.candidate(item, [med(TITLE + " X")])[0], "not_indexed")
        self.assertEqual(link.candidate(item, [med(), med(number="43")])[0], "ambiguous")

    def test_no_false_equivalence(self):
        self.assertNotEqual(link.normal("α result"), link.normal("β result"))
        self.assertEqual(link.normal("a B &amp; c"), ("a", "b", "c"))

    def test_title_check_for_id(self):
        item = original(group="ProGene", number="42")
        self.assertEqual(link.candidate(item, [med()])[0], "linked")
        self.assertEqual(link.candidate(item, [med(number="41")])[0], "not_indexed")
        self.assertEqual(link.candidate(item, [med(TITLE + " X")])[0], "title")
        self.assertEqual(link.candidate(dict(item, beginning="x"), [med()])[0], "title")

    def test_id_conflict(self):
        self.assertEqual(link.candidate(original(), [dict(med(), pmid="43")])[0], "conflicting_number")

    def test_short(self):
        self.assertEqual(link.candidate(original("a"), [med("a")])[0], "short")

    def test_no_subject_fields(self):
        obj = link.project(dict(med(), abstractText="private", citedByCount=10))
        self.assertEqual(set(obj) & {"abstractText", "citedByCount"}, set())


class Tracking(unittest.TestCase):
    def test_failed_attempt_kept(self):
        events = [event("begin"), event("failed"), event("begin", 2), event("ok", 2)]
        out, counts = link.request_records(events, [job()], 3)
        self.assertEqual(counts, {"failed": 1, "ok": 1})
        self.assertEqual(out["source"]["attempt"], 2)

    def test_repeated_success(self):
        events = [event("begin"), event("ok"), event("begin", 2), event("ok", 2)]
        self.assertRaises(ValueError, link.request_records, events, [job()], 3)

    def test_partial_or_skipped(self):
        for events in ([], [event("ok")], [event("begin")], [event("begin", 2), event("ok", 2)]):
            self.assertRaises(ValueError, link.request_records, events, [job()], 3)

    def test_not_replaceable(self):
        events = [event("begin"), dict(event("ok"), url=i.sha(b"y"))]
        self.assertRaises(ValueError, link.request_records, events, [job()], 3)

    def test_unavailable(self):
        events = [event(p, n) for n in range(1, 4) for p in ("begin", "failed")]
        result, counts = link.assemble([original()], [job()], events, lambda *_: self.fail())
        self.assertEqual(result[0]["reason"], "request")
        self.assertEqual(counts, {"failed": 3})

    def test_across_batches(self):
        jobs = [job(), job("later", 1)]
        events = [event(p, name=j["name"]) for j in jobs for p in ("begin", "ok")]
        source = [original(), dict(original(), index=1)]
        values = [med(), med(number="43")]
        result, _ = link.assemble(source, jobs, events, lambda j, _: [values[j["indexes"][0]]])
        self.assertEqual([r["reason"] for r in result], ["ambiguous", "ambiguous"])


if __name__ == "__main__":
    unittest.main()
