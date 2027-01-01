"""Offline tests of the fixed query, stop rules and local replay."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

import deposit_service as d


def answer():
    message = {"total-results": 37, "items-per-page": 1,
               "items": [{"DOI": "10.0000/test", "type": "journal-article"}]}
    return d.pack({"status": "ok", "message-type": "work-list", "message": message})


class Service(unittest.TestCase):
    def test_fields(self):
        address = urlsplit(d.address(d.PROBE[0], 1))
        self.assertEqual((address.scheme, address.netloc, address.path), ("https", "api.crossref.org", "/works"))
        q = parse_qs(address.query)
        self.assertEqual(set(q), {"filter", "query.title", "rows", "select"})
        self.assertEqual(q["query.title"], ["protein"])
        self.assertEqual(q["filter"], ["type:journal-article,from-pub-date:2026-01-01,until-pub-date:2026-01-31"])
        self.assertNotIn("abstract", q["select"][0])
        for n in [True, 0, 1001, 1.5]:
            self.assertRaises(ValueError, d.address, d.PROBE[0], n)
        self.assertRaises(ValueError, d.address, d.PROBE[1][::-1], 1)
        self.assertRaises(ValueError, d.address, ("2025-01-01", "2025-01-01"), 1)

    def test_strict(self):
        self.assertEqual(d.unpack(answer(), 1)[0], 37)
        for raw in [answer().replace(b"journal-article", b"posted-content"),
                    answer().replace(b'"DOI"', b'"other":0,"DOI"'),
                    answer().replace(b'"DOI"', b'"DOI":"10.0000/second","DOI"'),
                    answer().replace(b'"ok"', b'"error"')]:
            self.assertRaises(ValueError, d.unpack, raw, 1)
        self.assertRaises(ValueError, d.unpack, answer(), 3)

    def test_existing(self):
        with TemporaryDirectory() as name:
            folder = Path(name).resolve()
            log, replay, good = [], [], ("ok", 200, answer(), 0)
            get, sleep = Mock(return_value=good), Mock()
            for live, where in [(True, log), (False, replay)]:
                raw = d.one(folder, 0, d.PROBE[1], 1, live, where, fetch=get, pause=sleep)
                self.assertEqual(answer(), raw)
                d.finished(folder, where)
            self.assertEqual(log, replay)
            get.assert_called_once()
            sleep.assert_called_once_with(10.25)
            self.assertRaises(ValueError, d.one, folder, 0, d.PROBE[2], 1, True, [], fetch=get, pause=sleep)
            self.assertEqual(get.call_count, 1)
            (folder/"000-1.data").write_bytes(b"")
            self.assertRaises(ValueError, d.one, folder, 0, d.PROBE[1], 1, False, [])
            (folder/"extra").touch()
            self.assertRaises(ValueError, d.finished, folder, log)

    def test_restrictions(self):
        for reply in [("denied", 429, b"", 0), ("short", 403, b"", 0), ("redirect", 301, b"", 0),
                      ("connection", None, b"rate LIMIT", 0), ("temporary", 503, b"", 4000)]:
            with self.subTest(reply=reply), TemporaryDirectory() as name:
                get = Mock(return_value=reply)
                log = []
                self.assertRaises(ValueError, d.one, Path(name).resolve(), 0, d.PROBE[0], 1, True,
                                  log, fetch=get, pause=Mock())
                self.assertEqual(len(log), 1)
                get.assert_called_once()
        self.assertEqual(d.more_time("75"), 75)
        self.assertEqual(d.more_time("no-date"), 3601)

    def test_partial_and_retries(self):
        with TemporaryDirectory() as name:
            folder = Path(name).resolve()
            log, sleep = [], Mock()
            get = Mock(side_effect=[("temporary", 503, b"", 100), ("short", 200, b"", 0),
                                    ("connection", None, b"", 0)])
            self.assertRaises(ValueError, d.one, folder, 0, d.PROBE[0], 1, True, log, fetch=get, pause=sleep)
            self.assertEqual(get.call_count, 3)
            self.assertEqual([v.args[0] for v in sleep.call_args_list], [10.25, 100.25, 180.25])
            self.assertRaises(ValueError, d.finished, folder, log)
            (folder/"001-1.start").touch()
            self.assertRaises(ValueError, d.one, folder, 1, d.PROBE[1], 1, True, [], fetch=get, pause=sleep)
            self.assertEqual(get.call_count, 3)


if __name__ == "__main__":
    unittest.main()
