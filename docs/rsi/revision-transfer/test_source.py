"""Exercise pagination, censoring inputs, privacy and interruption on synthetic metadata."""
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
from urllib.error import HTTPError

import receipts as r
import source as s


SPAN = next(s.periods())
PIN = s.sha((s.AREA/"SAMPLING.md").read_bytes())


def make(**updates):
    item = {"server": "bioRxiv", "date": "2019-01-01", "doi": "10.1101/example",
            "title": "A protein — fold", "abstract": "Fake data", "version": "1",
            "published": "NA", "category": "bioinformatics", "authors": "Discard this"}
    item.update(updates)
    return item


def raw(cursor=0, total=2, records=None):
    rows = records if records is not None else [make(doi=f"10.1101/example{cursor}")]
    return s.encoded(dict(messages=[dict(category=SPAN[0].replace("_", " "), status="ok", cursor=cursor,
                                         count=len(rows), total=total)], collection=rows))


class Interface(TestCase):
    def test_time_and_scope(self):
        spans = list(s.periods())
        self.assertEqual(len(spans), 44)
        self.assertEqual(spans[0][1:], ("2019-01-01", "2019-03-31"))
        self.assertEqual(spans[-1][1:], ("2026-10-01", "2026-12-31"))
        self.assertTrue(s.url(spans[0], 0).endswith("?category=bioinformatics"))
        self.assertTrue(s.url(spans[1], 0).endswith("?category=cancer_biology"))
        with self.assertRaises(ValueError):
            s.project(make(category="bio_informatics"), spans[0])
        self.assertTrue(s.project(make(category="cancer biology"), spans[1])["work"])
        for cursor in (-1, True, 5000):
            with self.assertRaises(ValueError):
                s.url(SPAN, cursor)
        with self.assertRaises(ValueError):
            s.url(("other", *SPAN[1:]), 0)
        with self.assertRaises(ValueError):
            s.check_directory(s.AREA)

    def test_projection_keeps_no_text_or_personal_fields(self):
        a = s.project(make(), SPAN)
        self.assertEqual(a["first"], (3, 2, 1, 1))
        b = s.project(make(version="2", title="Something else", published="https://doi.org/10.9999/X"), SPAN)
        self.assertIsNone(b["first"])
        self.assertEqual(a["work"], b["work"])
        self.assertEqual(len(set(a["ids"]).intersection(b["ids"])), 2)
        for forbidden in (b"protein", b"example", b"10.9999", b"Discard", b"Fake"):
            self.assertNotIn(forbidden, s.encoded([a, b]))

    def test_word_boundaries(self):
        row = make(title="Glycoproteins", abstract="<i>PROTEINS</i> &amp; ＰＲＯＴＥＩＮ")
        self.assertEqual(s.project(row, SPAN)["first"], (1, 2, 0, 1))
        self.assertTrue(set(s.titles("A <i>b</i>")).intersection(s.titles("a b")))

    def test_frame_gap_doi_and_lexical_scope(self):
        spans = list(s.periods())
        self.assertEqual(len(set(spans)), 44)
        self.assertEqual(spans[11][2], "2020-06-30")
        self.assertEqual(spans[12][1], "2023-01-01")
        self.assertEqual(len(s.SCOPE), 22)
        for term in sorted(s.SCOPE):
            row = make(title=term, abstract="test")
            self.assertEqual(s.project(row, SPAN)["first"], (1, 1, int(term in s.TOPIC), 1))
            row = make(title="Title", abstract="About "+term.upper(), doi="10.123456/example")
            self.assertEqual(s.project(row, SPAN)["first"], (1, 2, 0, 1))
        row = make(title="proteinuria", abstract="nonenzymes")
        self.assertEqual(s.project(row, SPAN)["first"], (1, 1, 0, 0))
        with self.assertRaises(ValueError):
            s.url((s.SUBJECTS[0], "2021-01-01", "2021-03-31"), 0)

    def test_reject_malformed_records(self):
        for issue in (dict(version="0"), dict(date="2019-04-01"), dict(server="other"),
                      dict(category="cancer biology"), dict(doi="unusable"), dict(published="123")):
            with self.assertRaises(ValueError):
                s.project(make(**issue), SPAN)
        for value in [raw(1), raw(total=0), raw(records=[]), b"x"*(s.PAGE_LIMIT+1)]:
            with self.assertRaises(ValueError):
                s.parse(value, SPAN, 0)
        with self.assertRaises(ValueError):
            s.parse(raw(1), SPAN, 1, expected=3)

    def test_verified_resume_and_tamper_check(self):
        with TemporaryDirectory() as folder:
            base = Path(folder).resolve()
            def interrupted(root, span, cursor, total, tag):
                if cursor:
                    raise RuntimeError("interrupted")
                return r.obtain(root, span, cursor, total, tag, lambda _: raw(), lambda _: None)
            def finish(root, span, cursor, total, tag):
                self.assertEqual((1, 2), (cursor, total))
                return r.obtain(root, span, cursor, total, tag, lambda _: raw(1), lambda _: None)
            with self.assertRaises(RuntimeError):
                r.collect(base, PIN, True, interrupted, [SPAN])
            result = r.collect(base, PIN, True, finish, [SPAN])
            self.assertEqual(r.collect(base, PIN, spans=[SPAN]), result)
            page = base/result["periods"][0]["pages"][0][0]
            doc = s.read(page)
            doc["page"]["rows"][0]["first"][0] += 1
            page.write_bytes(s.encoded(doc))
            with self.assertRaises(ValueError):
                r.collect(base, PIN, spans=[SPAN])

    def test_throttle_stops_immediately_and_keeps_receipt(self):
        with TemporaryDirectory() as folder:
            base = Path(folder).resolve()
            exc = HTTPError(s.url(SPAN, 0), 429, "busy", {"Retry-After": "90"}, io.BytesIO())
            getter = mock.Mock(side_effect=exc)
            with mock.patch("builtins.print"), self.assertRaises(ValueError):
                r.obtain(base, SPAN, 0, None, "part", getter, lambda _: None)
            self.assertEqual(getter.call_count, 1)
            self.assertEqual(s.read(base/"part-try01.json")["http"], 429)

    def test_transient_error_is_retained(self):
        with TemporaryDirectory() as folder:
            base = Path(folder).resolve()
            getter = mock.Mock(side_effect=[TimeoutError(), raw()])
            delay = mock.Mock()
            with mock.patch("builtins.print"):
                result = r.obtain(base, SPAN, 0, None, "part", getter, delay)
            self.assertEqual(delay.call_args_list, [mock.call(2), mock.call(10)])
            self.assertEqual(s.read(base/"part-try01.json")["reason"], "TimeoutError")
            self.assertEqual(result["receipt"], "part-try02.json")
