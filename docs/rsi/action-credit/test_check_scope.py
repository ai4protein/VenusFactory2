"""In-memory tests of the independent survey checker. No study data required."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import unittest
from urllib.parse import urlencode

import check_scope as c


def key(value):
    return sha256(value.encode()).hexdigest()


def row(n, **changes):
    result = dict(number=str(n), title=key("t" + str(n)), venue=key("journal"),
                  doi=[], manual=True, indexed=True, protein=True, english=True,
                  literal=True, year=2020)
    result.update(changes)
    return result


def fixtures():
    pages, events = {}, []
    ids = ["1", "2", "3", "4"]
    origin = datetime(2020, 1, 1, tzinfo=timezone.utc)

    def add(page, group, rows, attempt=1, stage="success"):
        address = c.TREE if group is None else (
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?" +
            urlencode({"db": "pubmed", "tool": "VenusFactory2Bibliometrics",
                       "retmode": "xml", "id": ",".join(group)}))
        common = dict(request=key(address), page=page, attempt=attempt)
        events.append(dict(common, stage="started",
                           time=(origin + timedelta(seconds=len(events))).isoformat()))
        done = dict(common, stage=stage,
                    time=(origin + timedelta(seconds=len(events))).isoformat())
        if stage == "failed":
            done.update(error="HTTPError", status=500)
        if stage == "success":
            pages[page] = c.canonical(rows)
            done.update(response=key("raw"), projection=c.digest(pages[page]))
        events.append(done)

    add("hierarchy", None, ["D011506", "D888888"])
    add("batch-0000", ids, None, 1, "failed")
    add("batch-0000", ids, None, 2, "interrupted")
    add("batch-0000", ids, [row(1), dict(number="2", missing=True),
                            dict(number="3", book=True), dict(number="4", missing=True)], 3)
    add("batch-0000-missing", ["2", "4"], [row(2), dict(number="4", missing=True)])
    return ids, events, pages


class VerifyScope(unittest.TestCase):
    def test_draw_excludes_history_and_rejects_changed_frame(self):
        ids = [str(i) for i in range(1, 20)]
        expected = sorted(ids[3:], key=lambda s: key("index-scope-v1/" + s))[:8]
        frame = dict(unique=19, upper_bound=16, excluded=3)
        blocked = set(ids[:3])
        self.assertEqual(c.draw(ids, blocked, frame, 8), expected)
        for bad in (ids[::-1], ids[:-1], ids[1:] + [ids[-1]], ["01"] + ids[1:]):
            self.assertRaises(ValueError, c.draw, bad, blocked, frame, 8)
        self.assertRaises(ValueError, c.draw, ids, set(), frame, 8)
        self.assertRaises(ValueError, c.draw, ids, blocked, frame, 17)

    def test_recovery_and_absence(self):
        ids, events, pages = fixtures()
        rows = c.replay(ids, events, pages.__getitem__)
        self.assertEqual(rows, [row(1), row(2), dict(number="3", book=True),
                                dict(number="4", missing=True)])
        result = c.summarize(rows, [set() for _ in range(5)])
        self.assertEqual((result["missing"], result["books"]), (1, 1))
        self.assertEqual(result["flow"], dict(included=2, unavailable=2))

    def test_receipt_order_and_request_binding(self):
        ids, events, pages = fixtures()
        for j, change in ((2, dict(attempt=2)), (3, dict(status=403)),
                          (4, dict(time=events[3]["time"])), (6, dict(page="other")),
                          (7, dict(response="absent")), (8, dict(request=events[6]["request"])),
                          (9, dict(projection=events[7]["projection"]))):
            bad = deepcopy(events)
            bad[j].update(change)
            self.assertRaises(ValueError, c.replay, ids, bad, pages.__getitem__)
        for bad in (events[:-1], events[:-2], events + events[:2], events[2:]):
            self.assertRaises(ValueError, c.replay, ids, bad, pages.__getitem__)

    def test_reject_stale_projection_or_out_of_order_retry(self):
        ids, events, pages = fixtures()
        name = "batch-0000-missing"
        pages[name] = c.canonical([row(4), row(2)])
        self.assertRaisesRegex(ValueError, "digest", c.replay, ids, events, pages.__getitem__)
        events[-1]["projection"] = c.digest(pages[name])
        self.assertRaisesRegex(ValueError, "order", c.replay, ids, events, pages.__getitem__)

    def test_disallow_extra_fields_and_invalid_types(self):
        for bad in (row(1, extra="invalid"), row(1, title="text"), row(1, manual=1),
                    row(1, doi=[key("a")] * 2), row(1, year=False),
                    dict(number="1", missing=True, book=True)):
            self.assertRaises(ValueError, c.validate, bad)

    def test_collisions_include_excluded_rows_and_precedence(self):
        prior = [set(), {bytes.fromhex(key("old"))}, {key("d")}, {key("b")}, set()]
        rows = [row(1, english=False, protein=False, doi=[key("s")]),
                row(2, title=key("t1")), row(3, doi=[key("s")]),
                row(4, title=key("old"), doi=[key("d")]), row(5, doi=[key("d")]),
                row(6, venue=key("b")), row(7, venue=""), row(8, title=""),
                row(9, protein=False), row(10, indexed=False)]
        self.assertEqual(c.summarize(rows, prior)["flow"], dict(
            language_or_indexing=2, shared_title=1, shared_doi=1, earlier_title=1,
            earlier_doi=1, prior_venue=1, missing_journal=1, no_title=1, other_subject=1))
        self.assertRaises(ValueError, c.summarize, rows + rows[:1], prior)

    def test_nested_subgroups_and_boundaries(self):
        prior = [set(), set(), set(), set(), {key("journal")}]
        rows = [row(i, year=None) for i in range(48)] + [
            row(i, venue=key("new"), manual=i < 60, literal=(i < 54 or i == 61),
                doi=[key(str(i))]) for i in range(48, 72)]
        result = c.summarize(rows, prior)
        groups = result["nested"]
        self.assertEqual(result["title_literal"], 55)
        self.assertEqual(groups["all"]["overall"], dict(
            count=72, no_year=48, no_doi=48, capacity={"1": 2, "6": 2, "12": 2,
                                                       "24": 2, "48": 1}))
        for name, n in (("all", 24), ("manual", 12), ("manual_literal", 6)):
            self.assertEqual(groups[name]["fitted"]["count"], 48)
            self.assertEqual(groups[name]["fresh"]["count"], n)
            self.assertEqual(groups[name]["fresh"]["capacity"][str(n)], 1)
            self.assertEqual(groups[name]["fresh"]["capacity"][str(2 * n)], 0)
