"""Exercise the independent collector audit using only synthetic in-memory pages."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from urllib.parse import urlencode
import unittest

import check_collection as audit


def digest(text):
    return sha256(text.encode()).hexdigest()


def wire(value):
    return (json.dumps(value, separators=(",", ":"), sort_keys=True)+"\n").encode()


def record(number, year=None):
    item = dict(number=number, title=digest("protein"), doi="",
                tokens=[digest("record-link/v1/protein")[:24]], literal=True,
                date="2018-02-28", links=[], others=[], ambiguous=False)
    if year:
        item.update(year=year, venue="", elife=False)
    else:
        item.update(family=[number], family_missing=False)
    return item


def fixture(*, missing=True):
    """Three years, two MED pages in year one, two PPR batches, two types of retry."""
    events, blobs = [], {}

    def page(name, query, count, records, size, cursor="*", after="", retry=False):
        params = dict(query=query, resultType="core", format="json", pageSize=size, cursorMark=cursor)
        url = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?"+urlencode(params)
        blob = wire(dict(size=count, rows=records, cursor=after))
        blobs[name] = blob

        def add(attempt, stage, **fields):
            instant = datetime(2026, 1, 1, tzinfo=timezone.utc)+timedelta(minutes=len(events))
            events.append(dict(time=instant.isoformat(), stage=stage, request=digest(url),
                               name=name, attempt=attempt, **fields))

        if retry:
            add(1, "start")
            add(1, "interrupted")
            add(2, "start")
            add(2, "failed", error="HTTPError", status=503)
        attempt = 3 if retry else 1
        add(attempt, "start")
        add(attempt, "ok", received=digest("placeholder"), status=200,
            projection=sha256(blob).hexdigest(), size=101)

    ids = sorted("PPR"+str(i) for i in range(1, 82))
    cursor = "aB /+v=%%ñ"
    for year in range(2019, 2022):
        query = "SRC:MED AND HAS_PREPRINT:Y AND PUB_YEAR:%d AND (TITLE_ABS:protein OR TITLE_ABS:proteins)" % year
        if year == 2019:
            first = [record(str(i), year) for i in range(1, 201)]
            first[0]["links"] = ids
            first[1]["links"] = [ids[0]]
            page("med-2019-0000", query, 201, first, 200, after=cursor, retry=True)
            page("med-2019-0001", query, 201, [record("201", year)], 200, cursor=cursor)
        else:
            page(f"med-{year}-0000", query, 1, [record(str(year), year)], 200)

    def lookup(name, requested, returned):
        phrase = "SRC:PPR AND ("+" OR ".join(f"EXT_ID:{n}" for n in requested)+")"
        page(name, phrase, len(returned), [record(n) for n in returned], 80)

    lookup("ppr-1-0000", ids[:80], ids[1:80] if missing else ids[:80])
    lookup("ppr-1-0001", ids[80:], [] if missing else ids[80:])
    if missing:
        lookup("ppr-2-0000", [ids[0], ids[-1]], [ids[-1]])
    return events, blobs


def replace(events, pages, name, update):
    """Mutate a page and its receipt together to exercise structural checks."""
    data = json.loads(pages[name])
    update(data)
    pages[name] = wire(data)
    next(row for row in events if row["name"] == name and row["stage"] == "ok")["projection"] = (
        sha256(pages[name]).hexdigest())


class CollectionAudit(unittest.TestCase):
    def test_missing_second_search(self):
        events, pages = fixture()
        report, details, files = audit.replay(events, pages.__getitem__)
        self.assertEqual(report["stages"], dict(start=9, interrupted=1, failed=1, ok=7))
        self.assertEqual(report["med"], 203)
        self.assertEqual(report["by_year"], {2019: 201, 2020: 1, 2021: 1})
        self.assertEqual(report["literal_title"], 203)
        self.assertEqual(report["ppr_requested"], 81)
        self.assertEqual(report["ppr_returned"], 80)
        self.assertEqual(report["unresolved"], 1)
        self.assertEqual(details["med_pages"], {2019: 2, 2020: 1, 2021: 1})
        self.assertEqual(details["preprint_passes"][1], dict(requested=2, pages=1, returned=1, missing=1))
        self.assertEqual({s+".json" for s in files}, {s+".json" for s in pages})
        self.assertRaises(ValueError, audit.replay, events[:-2], pages.__getitem__)
        self.assertRaises(ValueError, audit.replay, events+events[-2:], pages.__getitem__)

    def test_no_optional_reads(self):
        events, pages = fixture(missing=False)
        report, detail, _ = audit.replay(events, pages.__getitem__)
        self.assertEqual(report["unresolved"], 0)
        self.assertEqual(detail["preprint_passes"][1]["pages"], 0)

    def test_order_and_retries(self):
        for pos, field, value in [(1, "stage", "failed"), (2, "attempt", 1), (3, "status", 403),
                                  (4, "request", "0"*64), (5, "projection", "0"*64),
                                  (6, "name", "med-2021-0000"), (7, "stage", "interrupted"),
                                  (8, "time", "2025-01-01T00:00:00+00:00")]:
            events, pages = fixture()
            events[pos][field] = value
            with self.subTest(pos=pos):
                self.assertRaises(ValueError, audit.replay, events, pages.__getitem__)

    def test_cursor_and_size(self):
        for name, edit in [("med-2019-0000", lambda r: r.update(cursor="*")),
                           ("med-2019-0000", lambda r: r.update(cursor="different")),
                           ("med-2019-0001", lambda r: r.update(size=202)),
                           ("ppr-1-0000", lambda r: r.update(size=78))]:
            events, pages = fixture()
            replace(events, pages, name, edit)
            with self.subTest(name=name):
                self.assertRaises(ValueError, audit.replay, events, pages.__getitem__)

    def test_cross_year_duplicate_and_unrequested_ids(self):
        for name, number in [("med-2021-0000", "2"), ("med-2019-0001", "1"),
                             ("ppr-2-0000", "PPR9999"), ("ppr-1-0000", "203")]:
            events, pages = fixture()
            replace(events, pages, name, lambda r: r["rows"][0].update(number=number))
            with self.subTest(name=name):
                self.assertRaises(ValueError, audit.replay, events, pages.__getitem__)

    def test_metadata_validation(self):
        for fields in (dict(literal=False), dict(doi="not a digest"), dict(date="2018-02-29"),
                       dict(links=["PPR1", "PPR1"]), dict(links=["1"]), dict(ambiguous=0),
                       dict(title=""), dict(tokens=["unknown"]), dict(year=2022), dict(extra="x")):
            row = record("1", 2020)
            row.update(fields)
            self.assertRaises(ValueError, audit.check_record, row, 2020)
        row = record("PPR8")
        row.update(family=["PPR9"])
        self.assertRaises(ValueError, audit.check_record, row, None)
