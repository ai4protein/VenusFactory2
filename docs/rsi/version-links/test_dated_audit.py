"""Closed, in-memory examples for the two retrieval attempts."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from urllib.parse import urlencode
import unittest

import check_dated as audit


def wire(data):
    return (json.dumps(data, separators=(",", ":"), sort_keys=True)+"\n").encode()


def sha(data):
    return sha256(data).hexdigest()


def record(number, year, stamp):
    row = dict(number=number, title="", doi="", tokens=[], literal=False, date=stamp,
               links=[], others=[], ambiguous=False)
    if year:
        row.update(year=year, venue="", elife=False)
    else:
        row.update(family=[number], family_missing=False)
    return row


class Pages:
    def __init__(self, day):
        self.now = datetime(2026, 1, day, tzinfo=timezone.utc)
        self.log = []
        self.files = {}

    def add(self, name, query, limit, total, rows, mark="*", after=""):
        kind = "idlist" if limit == 1000 else "core"
        args = dict(query=query, resultType=kind, format="json", pageSize=limit, cursorMark=mark)
        url = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?"+urlencode(args)
        blob = wire(dict(rows=rows, size=total, cursor=after))
        self.files[name] = blob
        for stage in ("start", "ok"):
            event = dict(name=name, stage=stage, request=sha(url.encode()), time=self.now.isoformat(),
                         attempt=1)
            if stage == "ok":
                event.update(status=200, size=8, received=sha(b"fake log"), projection=sha(blob))
            self.log.append(event)
            self.now += timedelta(seconds=1)

    def exact(self, source, step, needed, known):
        selected = sorted(needed)
        for offset in range(0, len(selected), 80):
            group = selected[offset:offset+80]
            rows = [known[k] for k in reversed(group) if k in known]
            q = "SRC:"+source+" AND ("+" OR ".join("EXT_ID:"+k for k in group)+")"
            self.add(f"{source.lower()}-{step}-{offset//80:04d}", q, 80, len(rows), rows)

    def alter(self, name, operation):
        page = json.loads(self.files[name])
        operation(page)
        self.files[name] = wire(page)
        for e in self.log:
            if e["name"] == name and e["stage"] == "ok":
                e["projection"] = sha(self.files[name])


def phrase(y):
    return "SRC:MED AND HAS_PREPRINT:Y AND PUB_YEAR:%s AND (TITLE_ABS:protein OR TITLE_ABS:proteins)" % y


def fixture():
    old, new = Pages(1), Pages(2)
    original, catalog = {}, {}
    for y, n in ((2019, 4303), (2020, 8167), (2021, 1001)):
        docs = []
        for i in range(n):
            when = f"{y}-{i%12+1:02d}-01"
            if y == 2021:
                when = "2021-01-01" if i < 500 else "2021-01-31"
            if y == 2019 and i == 0:
                when = "2018-12-18"
            if y == 2020 and i == 0:
                when = "2021-02-02"
            number = str(10000*(y-2019)+i+1)
            item = record(number, y, when)
            if number == "1":
                item["links"] = ["PPR1", "PPR2", "PPR3"]
            docs.append(item)
            catalog[number] = item

        if y != 2021:
            sequence = docs if y == 2019 else docs[:5400]+docs[5399:5599]
            mark = "*"
            for offset in range(0, len(sequence), 200):
                chunk = sequence[offset:offset+200]
                original.update({row["number"]:row for row in chunk})
                after = f"m=+%2F {offset}"
                old.add(f"med-{y}-{offset//200:04d}", phrase(y), 200, n, chunk, mark, after)
                mark = after

        new.add(f"count-{y}", phrase(y), 1000, n, sorted(r["number"] for r in docs)[:1000])
        points = ["1000-01-01"]+[f"{y}-{m:02d}-01" for m in range(1, 13)]+[f"{y+1}-01-01", "3000-01-01"]
        for lo, nxt in zip(points, points[1:]):
            hi = (datetime.fromisoformat(nxt)-timedelta(days=1)).date().isoformat()
            intervals = [(lo, hi)]
            if y == 2021 and lo == "2021-01-01":
                intervals.extend([(lo, "2021-01-16"), ("2021-01-17", hi)])
            for lower, upper in intervals:
                items = sorted(r["number"] for r in docs if lower <= r["date"] <= upper)
                new.add(f"bin-{y}-{lower}-{upper}", phrase(y)+f" AND FIRST_PDATE:[{lower} TO {upper}]",
                        1000, len(items), items[:1000])

    new.exact("MED", 1, set(catalog)-set(original), catalog)
    rep = [record("PPR"+str(i), None, "2017-12-01") for i in (1, 2)]
    new.exact("PPR", 1, ["PPR1", "PPR2", "PPR3"], {"PPR1":rep[0]})
    new.exact("PPR", 2, ["PPR2", "PPR3"], {"PPR2":rep[1]})
    lock = dict(attempts=old.log, stage="duplicate_publication", year=2020, page=27, position=0,
                rows=5600, distinct=5599, equal_projection=True, unique_both_years=9902,
                union=sha(wire(original)))
    return old, new, lock, sha(wire([catalog[x] for x in sorted(catalog)]))


class DatedAudit(unittest.TestCase):
    def test_complete_replay(self):
        old, new, lock, expected = fixture()
        report, details, before, after = audit.replay(lock, new.log, old.files.get, new.files.get)
        self.assertEqual(details["reused"], 9902)
        self.assertEqual(report["med_projection"], expected)
        self.assertEqual(report["med"], 13471)
        self.assertEqual(report["unresolved"], 1)
        self.assertEqual(details["annual"][2021], dict(count=1001, splits=1, leaves=15))
        self.assertEqual(details["med_lookup"]["requested"], 3569)
        self.assertEqual(details["preprint_passes"][1]["requested"], 2)
        self.assertEqual(before, set(old.files))
        self.assertEqual(after, set(new.files))
        with self.assertRaises(ValueError):
            audit.replay(lock, new.log[:-2], old.files.get, new.files.get)

    def test_prefix_duplicate_must_match(self):
        old, _, lock, _ = fixture()
        old.alter("med-2020-0027", lambda page: page["rows"][0].update(elife=True))
        with self.assertRaisesRegex(ValueError, "prefix records"):
            audit.prefix(lock, old.files.get)

    def test_leaf_membership(self):
        _, new, _, _ = fixture()
        new.alter("bin-2021-2021-01-01-2021-01-16", lambda page: page["rows"].__setitem__(-1, "20501"))
        subset = [e for e in new.log if e["name"].startswith(("count-2021", "bin-2021"))]
        stream = audit.cursor.Sequence(subset, new.files.get)
        with self.assertRaisesRegex(ValueError, "duplicate across intervals"):
            audit.calendar_roster(stream, 2021)

    def test_overfull_roster_must_be_subset(self):
        _, new, _, _ = fixture()
        new.alter("bin-2021-2021-01-01-2021-01-31", lambda page: page["rows"].__setitem__(-1, "29999"))
        subset = [e for e in new.log if e["name"].startswith(("count-2021", "bin-2021"))]
        with self.assertRaisesRegex(ValueError, "leaf union"):
            audit.calendar_roster(audit.cursor.Sequence(subset, new.files.get), 2021)

    def test_wrong_first_date(self):
        old, new, lock, _ = fixture()
        new.alter("med-1-0000", lambda page: page["rows"][0].update(date=""))
        with self.assertRaisesRegex(ValueError, "publication date"):
            audit.replay(lock, new.log, old.files.get, new.files.get)

    def test_wrong_first_date_on_reused_observation(self):
        old, new, lock, _ = fixture()
        new.alter("bin-2019-1000-01-01-2018-12-31", lambda page: page.update(rows=["2"]))
        new.alter("bin-2019-2019-02-01-2019-02-28",
                  lambda page: page.update(rows=sorted(["1"]+list(set(page["rows"])-{"2"}))))
        with self.assertRaisesRegex(ValueError, "publication date"):
            audit.replay(lock, new.log, old.files.get, new.files.get)
