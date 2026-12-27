"""Synthetic request history only. No live data, cache, endpoint or clock."""
from calendar import monthrange
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

import audit_lag as audit


def wire(data):
    return (json.dumps(data, separators=(",", ":"), sort_keys=True)+"\n").encode()


def digest(raw):
    return sha256(raw).hexdigest()


def phrase(lo, hi):
    return "SRC:MED AND (TITLE:protein OR TITLE:proteins) AND FIRST_PDATE:["+lo+" TO "+hi+"]"


class Archive:
    """A large New Year's Day, a second populated day and eleven empty months."""
    def page(self, name, query, obj, kind="idlist", size=1000, attempts=()):
        url = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?"+urlencode(
            dict(query=query, resultType=kind, format="json", pageSize=size, cursorMark="*"))
        for i, stage in enumerate((*attempts, "ok"), 1):
            common = dict(name=name, request=digest(url.encode()), attempt=i,
                          time="2026-01-02T00:00:00+00:00")
            self.log.append(dict(common, stage="start"))
            row = dict(common, stage=stage)
            if stage == "failed":
                row.update(status=503, error="HTTPError")
            elif stage == "ok":
                row.update(status=200, size=40, received="a"*64, projection=digest(wire(obj)))
            self.log.append(row)
        self.pages[name] = obj

    def ids(self, name, query, numbers, attempts=()):
        item = dict(rows=sorted(numbers[:1000]), cursor="", size=len(numbers))
        self.page(name, query, item, attempts=attempts)

    @staticmethod
    def row(key, day):
        return dict(number=key, date=day, year=2023, title="c"*64, doi="", venue="b"*64,
                    electronic="", indexed="", literal=True, elife=False, ambiguous=False,
                    links=[], others=[])

    def __init__(self):
        self.log, self.pages = [], {}
        counts = {str(y): 1043 for y in range(2022, 2026)}
        for y, n in counts.items():
            self.page("n-"+y, phrase(y+"-01-01", y+"-12-31"), n, size=1)
        self.page("sample", phrase("2018-01-01", "2018-01-07"), {}, "core", 10)
        self.frame = dict(counts=counts, events=self.log, sampled=10, fields=dict(aDate=3),
                          exclusion=digest(wire([])))
        self.log, self.pages = [], {}
        jan = "2022-01-01"
        keys = list(map(str, range(1, 1044)))
        for day in (31, 16, 8, 4, 2, 1):
            end = f"2022-01-{day:02d}"
            self.ids(f"ids-{jan}-{end}", phrase(jan, end), keys if day > 1 else keys[:-1])
        self.stop = dict(stop="single day exceeds ID limit", events=deepcopy(self.log),
                         pages={n: [v["size"], len(v["rows"])] for n, v in self.pages.items()})
        # The first complement is also truncated. Require two partitions.
        rest = phrase(jan, jan)
        for i, (cut, left, right) in enumerate((
                ("2021-12-31", keys[:10], keys[10:-1]),
                ("2022-01-31", keys[10:100], keys[100:-1]))):
            part = "CREATION_DATE:[1000-01-01 TO "+cut+"]"
            self.ids(f"split-{jan}-{i}-a", rest+" AND "+part, left)
            rest += " NOT "+part
            self.ids(f"split-{jan}-{i}-b", rest, right,
                     ("failed", "interrupted") if i == 0 else ())
        for day, end in ((2, 2), (3, 4), (5, 8), (9, 16), (17, 31)):
            lo, hi = f"2022-01-{day:02d}", f"2022-01-{end:02d}"
            self.ids("ids-"+lo+"-"+hi, phrase(lo, hi), keys[-1:] if day == 2 else [])
        for month in range(2, 13):
            first = f"2022-{month:02d}-01"
            last = f"2022-{month:02d}-{monthrange(2022, month)[1]}"
            self.ids("ids-"+first+"-"+last, phrase(first, last), [])
        rows = [self.row(k, jan) for k in keys[:-1]]
        for i in range(0, len(rows), 80):
            block = rows[i:i+80]
            query = "SRC:MED AND ("+" OR ".join("EXT_ID:"+r["number"] for r in block)+")"
            self.page(f"core-{jan}-{jan}-{i}", query, block, "core", 80)
        day2 = "2022-01-02"
        last = self.row(keys[-1], day2)
        self.page(f"core-{day2}-{day2}", phrase(day2, day2), [last], "core", 500)
        self.collection = dict(frame=digest(wire(self.frame)), count=len(keys), bins=2,
                               requests=dict(Counter(r["stage"] for r in self.log)),
                               log=digest(wire(self.log)), projections=digest(wire(rows+[last])))

    def replay(self):
        return audit.replay(self.frame, self.stop, self.log, self.collection,
                            lambda name: wire(self.pages[name]))

    def resign(self, name):
        receipt, = (r for r in self.log if r["name"] == name and r["stage"] == "ok")
        receipt["projection"] = digest(wire(self.pages[name]))
        self.collection["log"] = digest(wire(self.log))


class LagAudit(unittest.TestCase):
    def test_complete_two_pass_retrieval(self):
        f = Archive()
        result, files = f.replay()
        self.assertEqual(result, f.collection)
        self.assertEqual(files, set(f.pages))
        self.assertEqual(result["requests"]["interrupted"], 1)
        self.assertEqual(result["requests"]["failed"], 1)

    def test_prefix_queries_and_order(self):
        f = Archive()
        f.stop["pages"]["ids-2022-01-01-2022-01-01"][0] += 1
        with self.assertRaisesRegex(ValueError, "prefix pages"):
            f.replay()
        f = Archive()
        f.log[1]["projection"] = "9"*64
        with self.assertRaisesRegex(ValueError, "original stop"):
            f.replay()
        f = Archive()
        f.log[-2]["request"] = "d"*64
        with self.assertRaisesRegex(ValueError, "request order"):
            f.replay()
        f = Archive()
        f.log.extend(f.log[-2:])
        with self.assertRaisesRegex(ValueError, "unexpected requests"):
            f.replay()

    def test_response_and_retry_history(self):
        for key, value in (("status", 403), ("attempt", 2), ("stage", "ok"),
                           ("error", "ValueError"), ("time", "2018-01-01T00:00:00+00:00")):
            f = Archive()
            failed, = (r for r in f.log if r["stage"] == "failed")
            failed[key] = value
            with self.subTest(field=key), self.assertRaises(ValueError):
                f.replay()
        f = Archive()
        f.log[-1]["size"] = 40_000_001
        with self.assertRaisesRegex(ValueError, "response metadata"):
            f.replay()

    def test_creation_and_calendar_drift(self):
        for key, removed, added in (("split-2022-01-01-1-b", "101", "10"),
                                    ("split-2022-01-01-0-b", "11", "999999"),
                                    ("ids-2022-01-02-2022-01-02", "1043", "101")):
            f = Archive()
            items = f.pages[key]["rows"]
            items.remove(removed)
            items.append(added)
            items.sort()
            f.resign(key)
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "overlap|drift|duplicate"):
                f.replay()
        f = Archive()
        f.frame["counts"]["2022"] += 1
        f.frame["events"][1]["projection"] = digest(wire(1044))
        with self.assertRaisesRegex(ValueError, "annual census"):
            f.replay()

    def test_core_allowlist_and_membership(self):
        key = "core-2022-01-01-2022-01-01-0"
        for field, value in (("date", "2022-01-02"), ("indexed", "invalid"), ("number", "1099"),
                             ("title", "raw"), ("links", ["9"]), ("extra", "unexpected")):
            f = Archive()
            f.pages[key][0][field] = value
            f.resign(key)
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "core|date|opaque"):
                f.replay()
        f = Archive()
        f.pages[key].reverse()
        with self.assertRaisesRegex(ValueError, "projection hash"):
            f.replay()
        f.resign(key)
        with self.assertRaisesRegex(ValueError, "core membership"):
            f.replay()

    def test_public_and_private_bindings(self):
        f = Archive()
        contents = {audit.HERE/"lag_frame.json": wire(f.frame),
                    audit.HERE/"lag_collection.json": wire(f.collection),
                    audit.HERE/"lag_log.json": wire(f.log),
                    audit.HERE/"day_stop.json": wire(f.stop),
                    audit.CACHE/"attempts.jsonl": b"".join(map(wire, f.log))}
        contents.update({audit.CACHE/(k+".json"): wire(v) for k, v in f.pages.items()})
        directory = [p for p in contents if p.parent == audit.CACHE]
        with patch.object(audit, "FRAME", digest(wire(f.frame))), \
                patch.object(audit, "DAY_STOP", digest(wire(f.stop))), \
                patch.object(audit, "_direct"), patch.object(audit, "_read", side_effect=contents.__getitem__), \
                patch.object(audit.Path, "iterdir", return_value=directory):
            self.assertEqual(audit.verify_closed(), f.collection)
            contents[audit.CACHE/"attempts.jsonl"] = b""
            with self.assertRaisesRegex(ValueError, "private log"):
                audit.verify_closed()
        f.collection["count"] += 1
        with self.assertRaisesRegex(ValueError, "collection summary"):
            f.replay()


if __name__ == "__main__":
    unittest.main()
