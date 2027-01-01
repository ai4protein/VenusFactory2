"""Offline protocol and stop conditions. All identifiers here are synthetic."""
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from urllib import parse

import archive_client as client
import calendar_days as cal

DAY = "2022-10-12"
Q = cal.term(DAY)
URL = client.url(Q, "idlist", 1000)


def reply(nums, total=None, cursor="next", echo=Q, extra=None):
    return client.pack(dict(
        hitCount=len(nums) if total is None else total,
        request=dict(queryString=echo, pageSize=1000, resultType="idlist"),
        nextCursorMark=cursor,
        resultList=dict(result=[dict(source="MED", id=str(i), **(extra or {})) for i in nums]),
    ))


class Frame(TestCase):
    def test_dates(self):
        days = [date.fromisoformat(x) for x in cal.dates()]
        self.assertEqual(len(days), 240)
        self.assertEqual(days, sorted(set(days)))
        self.assertEqual(days[0].year, 2016)
        self.assertEqual(days[-1].year, 2025)
        for i, day in enumerate(days):
            lo, hi = (15, 28) if i % 2 else (2, 14)
            self.assertLessEqual(lo, day.day)
            self.assertLessEqual(day.day, hi)
            self.assertEqual(day.month, 1 + i // 2 % 12)
            for d in range(lo, hi + 1):
                self.assertLessEqual(client.order("day", day.isoformat()),
                                     client.order("day", day.replace(day=d).isoformat()))

    def test_query(self):
        self.assertEqual(parse.parse_qs(parse.urlsplit(URL).query), dict(
            query=[Q], resultType=["idlist"], cursorMark=["*"], format=["json"], pageSize=["1000"]))
        for arg in ("", "x", "SRC:MED AND bad\n"):
            with self.assertRaises(ValueError):
                client.url(arg, "idlist", 1000)

    def test_two_pages(self):
        data = [reply(range(1, 1001), 1001, "#1+2"), reply([1001], 1001)]
        links = []

        def fake(_, label, uri, *args):
            links.append((label, parse.parse_qs(parse.urlsplit(uri).query)["cursorMark"][0]))
            return data.pop(0)

        self.assertEqual(cal.lookup(1, DAY, None, False, [], fake), [str(x) for x in range(1, 1002)])
        self.assertEqual(links, [("day-001-00", "*"), ("day-001-01", "#1+2")])

    def test_invalid_page(self):
        for raw in (reply([1, 1]), reply([0]), reply(["123a"]), reply([2], echo="other"),
                    reply([], 1), reply([2], extra={"title": "test"}), reply([], False),
                    b'{"errMsg":"upstream"}'):
            with self.assertRaises(ValueError):
                cal.members(raw, Q)
        self.assertEqual(cal.members(reply([]), Q)[:2], (0, []))

    def test_pagination_errors(self):
        for data in ([reply([1], 2)], [reply(range(1, 1001), 1001, "*")],
                     [reply(range(1, 1001), 1001), reply([1], 1001)],
                     [reply(range(1, 1001), 1001), reply([1001], 1002)]):
            with self.assertRaises(ValueError):
                cal.lookup(0, DAY, None, False, [], lambda *a: data.pop(0))

    def test_order_and_cross_month_exclusion(self):
        a = [(DAY, [str(i) for i in range(1, 310)]), ("2022-10-22", ["9", "505"]),
             ("2022-11-21", ["505", "72", "601"]), ("2022-12-02", [])]
        values, summary, clashes = cal.choose(a)
        self.assertEqual((len(values), clashes), (241, 3))
        self.assertTrue({"9", "505", "72"}.isdisjoint(dict(values)))
        self.assertEqual(summary["2022-12"], dict(available=0, kept=0))
        self.assertEqual(summary["2022-10"], dict(available=307, kept=240))
        self.assertEqual(cal.choose(list(reversed(a)))[0], values)
        with self.assertRaises(ValueError):
            cal.choose([(DAY, ["1", "1"])])


class Access(TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name).resolve()
        self.log = []
        self.delays = []
        self.now = datetime(2025, 7, 1, tzinfo=timezone.utc)
        p = patch.object(client, "utc", lambda: self.now.isoformat())
        p.start()
        self.addCleanup(p.stop)

    def pause(self, interval):
        self.delays.append(interval)
        self.now += timedelta(seconds=interval)

    def call(self, responses, online=True, link=URL):
        return client.request_one(self.dir, "day-001-00", link, online, self.log,
                                  lambda _: responses.pop(0), self.pause)

    def test_ledger(self):
        raw = reply([3])
        self.assertEqual(self.call([("connection", None, b""), ("temporary", 502, b""),
                                    ("ok", 200, raw)]), raw)
        self.assertEqual(self.delays, [5.25, 45.25, 120.25])
        client.verify_log(self.dir, self.log)
        self.log.clear()
        self.assertEqual(self.call([], False), raw)
        self.assertEqual(self.call([]), raw)
        with self.assertRaises(ValueError):
            client.verify_log(self.dir, self.log)
        with self.assertRaises(ValueError):
            self.call([], link=URL + "5")
        (self.dir / "day-001-00-3.bin").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.call([], False)

    def test_spacing(self):
        self.call([("short", 200, b"{"), ("ok", 200, reply([]))])
        self.log[1][0]["utc"] = self.log[0][1]["utc"]
        with self.assertRaisesRegex(ValueError, "request separation"):
            client.verify_log(self.dir, self.log)

    def test_no_repeating(self):
        with self.assertRaisesRegex(ValueError, "missing reply"):
            self.call([], False)
        with self.assertRaisesRegex(ValueError, "budget exhausted"):
            self.call([("temporary", 503, b"")] * 3)
        with self.assertRaisesRegex(ValueError, "budget exhausted"):
            self.call([])
        self.assertEqual(len(self.delays), 3)

    def test_explicit_stop(self):
        for kind, code, body in (("denied", 403, b""), ("temporary", 429, b""),
                                 ("redirect", 301, b""), ("short", 401, b""), ("short", 302, b""),
                                 ("temporary", 503, b"rate limit")):
            with TemporaryDirectory() as folder:
                self.dir = Path(folder).resolve()
                with self.assertRaises(ValueError):
                    self.call([(kind, code, body)])
                with self.assertRaises(ValueError):
                    self.call([])
                self.assertEqual(len(list(self.dir.iterdir())), 3)

    def test_interruption(self):
        (self.dir / "day-001-00-1.start").touch()
        with self.assertRaisesRegex(ValueError, "unclosed"):
            self.call([])
        self.assertEqual(len(self.delays), 0)
