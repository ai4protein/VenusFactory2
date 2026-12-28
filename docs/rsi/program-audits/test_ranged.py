"""Synthetic range acquisition, restart and replay using in-memory files only."""

from copy import deepcopy
from datetime import date, timedelta
import json
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import ranged
from test_collect import _hash, _item, _Memory, _Opener, _response


def _preview(total):
    return _response([_item(7), _item(8)], total, "PrivateCursor")


def _responses():
    # Split April 1-2 by publication day, then April 1 by index date.
    return [_preview(4), _preview(3),
            _response([_item(1, firstIndexDate="2026-01-01"),
                       _item(2, firstIndexDate="2026-06-16")]),
            _response([_item(3, firstIndexDate="2026-06-17")]),
            _response([_item(4, "2026-04-02")])]


class RangedTest(unittest.TestCase):
    def setUp(self):
        self.files = {}
        self.folder = _Memory(self.files)
        self.ledger = self.folder / "ledger"
        self.enterContext(patch.object(ranged, "LEDGER", self.ledger))
        self.enterContext(patch.object(ranged, "write", self._record))
        self.enterContext(patch.object(ranged, "SIZE", 2))
        self.enterContext(patch.object(ranged.io, "SIZE", 2))
        self.enterContext(patch.object(ranged.io, "audit", side_effect=AssertionError))
        actual = ranged.io.request

        def request(*args, **kwargs):
            return actual(*args, **kwargs, sleep=lambda _: None)

        self.enterContext(patch.object(ranged.io, "request", side_effect=request))

    def _record(self, event):
        self.files["ledger"] = self.files.get("ledger", b"") + ranged.pack(event) + b"\n"

    def _events(self):
        return [json.loads(row) for row in self.files["ledger"].splitlines()]

    def _acquire(self, *responses, days=2):
        self.opener = _Opener(*responses)
        with patch.object(ranged, "DATES", {4: days}), patch("builtins.print"), \
                patch.object(ranged, "build_opener", return_value=self.opener):
            return ranged.retrieve(self.folder, live=True, ledger=self.ledger)

    def _replay(self, events, changes=None, days=2):
        content = b"".join(ranged.pack(r) + b"\n" for r in events)
        folder = _Memory(self.files | {"ledger": content} | (changes or {}))
        with patch.object(ranged, "DATES", {4: days}), \
                patch.object(ranged, "build_opener", side_effect=AssertionError), \
                patch.object(ranged, "write", side_effect=AssertionError):
            return ranged.retrieve(folder, ledger=folder / "ledger")

    def test_partition_geometry(self):
        spans = [span for month in range(2, 8) for span in ranged.spans(month)]
        cursor = date(2026, 2, 1)
        day = timedelta(1)
        for a, b, c, d in spans:
            self.assertEqual(a, cursor)
            self.assertEqual(a.month, b.month)
            self.assertTrue(a <= b <= a + 3 * day)
            self.assertEqual((c, d), (date(2026, 1, 1), date(2026, 11, 30)))
            cursor = b + day
        self.assertEqual(cursor, date(2026, 8, 1))
        a, b, c, d = spans[0]
        self.assertEqual(ranged.split(spans[0]), ((a, a + day, c, d), (b - day, b, c, d)))
        self.assertEqual(ranged.split((a, a, c, d)),
                         ((a, a, c, date(2026, 6, 16)), (a, a, date(2026, 6, 17), d)))
        with self.assertRaises(ValueError):
            ranged.split((a, a, c, c))

    def test_nested_split_and_replay(self):
        original = self._acquire(*_responses())
        events = self._events()
        self.assertEqual(len(ranged.paired(events)), 5)
        self.assertEqual(events[-1]["monthly"], {"4": 4})
        self.assertEqual(events[-1]["records"], 4)
        for n, total in [(1, 4), (2, 3)]:
            self.assertEqual(json.loads(self.files[f"slice-{n}.json"]), dict(rows=[], total=total))
        data, fit, development = original
        self.assertEqual([r["i"] for r, _ in data], [_hash(_item(i)["id"]) for i in range(1, 5)])
        self.assertEqual(fit, [])
        self.assertEqual(sum(map(len, development.values())), 4)
        params = [parse_qs(urlsplit(u).query) for u in self.opener.requests]
        self.assertTrue(all(q["cursorMark"] == ["*"] and q["pageSize"] == ["2"] for q in params))
        self.assertIn("FIRST_IDATE:[2026-01-01 TO 2026-06-16]", params[2]["query"][0])
        self.assertIn("FIRST_PDATE:[2026-04-02 TO 2026-04-02]", params[4]["query"][0])
        self.assertEqual(ranged.pack(self._replay(events)), ranged.pack(original))
        for token in (b"PrivateCursor", b"FictionalTitle", b"98765430", b"SecretAlias"):
            self.assertNotIn(token, self.files["ledger"])

    def test_empty_index_partition(self):
        for raw in (_response([]), b'{"hitCount":0,"resultList":{}}'):
            with self.assertRaises(ValueError):
                ranged.io.parse(raw, 4, 0, None)
            self.assertEqual(ranged.io.parse(raw, 4, 0, None, allow_zero=True),
                             dict(rows=[], total=0, next=None))
        for raw in (b'{"hitCount":0}', _response([_item(1)], 0), _response([], 1)):
            with self.assertRaises((ValueError, KeyError)):
                ranged.io.parse(raw, 4, 0, None, allow_zero=True)
        result = self._acquire(_preview(3), _response([]), _preview(3),
                               _response([_item(i, firstIndexDate="2026-07-01") for i in (1, 2)]),
                               _response([_item(3)]), days=1)
        self.assertEqual(len(result[0]), 3)
        self.assertEqual(self._events()[-1]["monthly"], {"4": 3})
        self.assertEqual(ranged.pack(self._replay(self._events(), days=1)), ranged.pack(result))

    def test_resume_preserves_failure_and_skips_saved_slices(self):
        steps = _responses()
        with self.assertRaisesRegex(RuntimeError, "Request stopped"):
            self._acquire(*steps[:2], (503, {}), (404, {}))
        events = self._events()
        self.assertEqual([e["http"] for e in events if e["state"] == "failed"], [503, 404])
        self.assertEqual(len(ranged.paired(events)), 2)
        self.assertNotIn("slice-3.json", self.files)
        self._record(dict(stage="stopped", state="failed", kind="RuntimeError"))
        old = deepcopy(self.files)
        original = self._acquire(*steps[2:])
        self.assertTrue(self.files["ledger"].startswith(old["ledger"]))
        self.assertEqual(len(self.opener.requests), 3)
        for name in ("slice-1.json", "slice-2.json"):
            self.assertEqual(self.files[name], old[name])
        self.assertEqual(ranged.pack(self._replay(self._events())), ranged.pack(original))
        with self.assertRaises(ValueError):
            self._acquire()

    def test_bad_counts_or_dates_do_not_complete(self):
        cases = [(_preview(3), _response([_item(1)]), _response([_item(2, "2026-04-02")])),
                 (_response([_item(1, "2026-04-03")]),),
                 (_preview(3), _preview(3), _response([_item(1)]))]
        for steps in cases:
            self.files.clear()
            with self.assertRaises(ValueError):
                self._acquire(*steps)
            self.assertFalse(any(e["stage"] == "complete" for e in self._events()))
            self.assertGreater(len(ranged.paired(self._events())), 0)

    def test_failed_count_is_not_free_text(self):
        raw = _response([], count="SecretAlias")
        with self.assertRaises(RuntimeError):
            self._acquire(raw)
        failure, = self._events()
        self.assertEqual(failure["state"], "failed")
        self.assertIsNone(failure["found"])
        self.assertNotIn(b"SecretAlias", self.files["ledger"])

    def test_reject_orphans_and_tampered_receipts(self):
        self._acquire(*_responses())
        events = self._events()
        for bad in (events[1:], events[:1], events[:-1], events + events[-1:],
                    events[:2] + events, events[2:4] + events[:2] + events[4:]):
            with self.assertRaises(ValueError):
                self._replay(bad)
        for n, field, value in ((0, "http", 404), (0, "request", "bad"), (0, "found", 3),
                                (0, "records", 1), (1, "state", "failed"), (1, "total", 5),
                                (1, "digest", "bad"), (-1, "roster", "bad"),
                                (-1, "monthly", {"4": 7})):
            bad = deepcopy(events)
            bad[n][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self._replay(bad)
        for field, value in (("request", "bad"), ("page", 9), ("month", 2)):
            bad = deepcopy(events)
            bad[0][field] = bad[1][field] = value
            with self.assertRaises(ValueError):
                self._replay(bad)
        with self.assertRaises(ValueError):
            self._replay(events, {"slice-4.json": self.files["slice-4.json"] + b" "})


if __name__ == "__main__":
    unittest.main()
