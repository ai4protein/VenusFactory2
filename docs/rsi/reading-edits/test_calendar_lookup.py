"""Offline synthetic checks. Every opener and sleep is mocked."""
from hashlib import sha256
from io import BytesIO
import json
import unittest
from unittest.mock import call, patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit

import calendar_lookup as calendar


def body(rows, hits=None):
    result = dict(hitCount=len(rows) if hits is None else hits, resultList=dict(result=rows))
    return json.dumps(result).encode("ascii")


def record(key, **kw):
    row = dict(id=key, source="MED", pmid=key, firstPublicationDate="2004-02-29",
               journalIssn="1234-567x", journalTitle="Hidden Journal", title="private article")
    return {**row, **kw}


class Reply(BytesIO):
    def __init__(self, url, content):
        super().__init__(content)
        self.url = url
        self.code = 200
        self.headers = {}

    def geturl(self):
        return self.url


class CalendarTests(unittest.TestCase):
    def setUp(self):
        builder = patch.object(calendar, "build_opener")
        sleeper = patch.object(calendar.time, "sleep")
        self.builder = builder.start()
        self.sleep = sleeper.start()
        self.addCleanup(builder.stop)
        self.addCleanup(sleeper.stop)
        self.open = self.builder.return_value.open
        self.audit = []
        self.keys = ["987654321", "876543210"]

    def run_lookup(self, raw, ids=None):
        self.open.side_effect = lambda req, timeout: Reply(req.full_url, raw)
        return calendar.lookup(self.keys if ids is None else ids, self.audit.append)

    def assert_private(self, text):
        for item in self.keys + ["http://", "https://", "ebi.ac.uk", "EXT_ID", "private article",
                                 "Hidden Journal", "1234-567x"]:
            self.assertNotIn(item, text)

    def test_reject_inputs_before_io(self):
        for ids in (["0"], ["12", "12"], ["-1"], ["+2"], ["1\n"], ["01"], [" 1"],
                    ["\u0663"], ["1234567890"], [1], ["1 OR *"], "123", [None]):
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                calendar.lookup(ids, self.audit.append)
        late = [str(v) for v in range(1, calendar.BATCH+1)] + ["1"]
        with self.assertRaises(ValueError):
            calendar.lookup(late, self.audit.append)
        self.assertEqual(calendar.lookup([], self.audit.append), {})
        self.builder.assert_not_called()
        self.assertEqual(self.audit, [])

    def test_exact_lite_get_and_projection(self):
        first, second = self.keys
        raw = body([record(second, journalIssn=None, journalTitle="  J. \uff21-lpha  "),
                    record(first)])
        result = self.run_lookup(raw)
        self.assertEqual(result, {first:(2004,"issn:1234567X"),second:(2004,"title:jalpha")})
        request = self.open.call_args.args[0]
        url = urlsplit(request.full_url)
        self.assertEqual(request.get_method(), "GET")
        self.assertEqual(url.scheme, "https")
        self.assertEqual(url.netloc, "www.ebi.ac.uk")
        self.assertEqual(url.path, "/europepmc/webservices/rest/search")
        self.assertEqual(parse_qs(url.query),dict(query=["SRC:MED AND EXT_ID:("+first+" OR "+second+")"],
                                                  resultType=["lite"],format=["json"],pageSize=["2"]))
        self.assertIsNone(self.builder.call_args.args[0].redirect_request())
        event, = self.audit
        self.assertEqual((event["kept"],event["title_fallback"],event["missing"]), (2,1,0))
        self.assertEqual(event["response_sha256"], sha256(raw).hexdigest())
        self.assert_private(json.dumps(event))

    def test_missing_dates_and_journals_no_guessing(self):
        ids = [str(i) for i in range(1,8)]
        rows = [record("1", firstPublicationDate=None, pubYear="2004"),
                record("2", firstPublicationDate="2001-02-29"),
                record("3", firstPublicationDate="2004"),
                record("4", journalIssn="", journalTitle=" - "),
                record("5", firstPublicationDate="2004-13-05",journalTitle=None,journalIssn=None),
                record("6", journalIssn="1234567X")]
        self.assertEqual(self.run_lookup(body(rows),ids), {"6":(2004,"issn:1234567X")})
        event, = self.audit
        self.assertEqual([event[k] for k in ("absent","missing_date","missing_journal","missing")],
                         [1,4,2,6])

    def test_empty_matches_and_throttled_batches(self):
        ids = [str(i) for i in range(1, calendar.BATCH+3)]
        self.assertEqual(self.run_lookup(b'{"hitCount":0}',ids), {})
        self.assertEqual([(r["batch"],r["missing"]) for r in self.audit],[(1,calendar.BATCH),(2,2)])
        self.sleep.assert_called_once_with(1)
        self.assertEqual(self.open.call_count, 2)

    def test_reject_untrusted_payloads(self):
        first, second = self.keys
        for raw in (body([record(first),record(first, firstPublicationDate=None)]),
                    body([record(first, pmid=second)]), body([record("7")]),
                    body([record(first, source="PMC")]), body([record(first)],hits=2),
                    body([record(first)],hits=True), body([None]), b'{"hitCount":-1}',
                    b'{"hitCount":0,"error":"private article"}',
                    b'{"hitCount":1}', b'{"hitCount":0,"resultList":false}', b"private article"):
            with self.subTest(raw=raw), self.assertRaises(RuntimeError) as failure:
                self.run_lookup(raw)
            event = self.audit.pop()
            self.assertEqual((event["status"],event["attempt"]),("failed",1))
            self.assertEqual(event["response_sha256"],sha256(raw).hexdigest())
            self.assert_private(str(failure.exception)+json.dumps(event))
        self.sleep.assert_not_called()

    def test_cross_batch_contamination(self):
        with patch.object(calendar,"BATCH",1), self.assertRaises(RuntimeError):
            self.run_lookup(body([record(self.keys[0])]))
        self.assertEqual([v["status"] for v in self.audit], ["success","failed"])
        self.assertEqual(self.audit[-1]["reason"], "unexpected_record")

    def test_http_retry_and_transport_recovery(self):
        secret = b"private article"
        raw = body([record(self.keys[0])])
        def open_mock(req, timeout):
            if self.open.call_count==1:
                raise HTTPError(req.full_url,429,"private article",{"Retry-After":"7"},BytesIO(secret))
            if self.open.call_count==2:
                raise URLError(req.full_url)
            return Reply(req.full_url,raw)
        self.open.side_effect = open_mock
        self.assertEqual(calendar.lookup(self.keys,self.audit.append),
                         {self.keys[0]:(2004,"issn:1234567X")})
        self.assertEqual([v["response_sha256"] for v in self.audit],
                         [sha256(secret).hexdigest(),None,sha256(raw).hexdigest()])
        self.assertEqual([(v["batch"],v["attempt"],v["status"]) for v in self.audit],
                         [(1,1,"failed"),(1,2,"failed"),(1,3,"success")])
        self.assertEqual(self.sleep.call_args_list,[call(7),call(4)])
        self.assert_private(json.dumps(self.audit))

    def test_fatal_status_or_long_cooldown_is_not_retried(self):
        for code in (302,403,429):
            def failed(req, timeout):
                raise HTTPError(req.full_url,code,"private article",{"Retry-After":"121"},BytesIO(b""))
            self.open.side_effect = failed
            with self.assertRaises(RuntimeError):
                calendar.lookup(self.keys,self.audit.append)
            self.assertEqual(self.audit.pop()["http"],code)
        self.sleep.assert_not_called()

    def test_transport_limit_and_clean_exception(self):
        self.open.side_effect = TimeoutError("private article")
        with self.assertRaises(RuntimeError) as failure:
            calendar.lookup(self.keys,self.audit.append)
        self.assertIsNone(failure.exception.__context__)
        self.assert_private(str(failure.exception))
        self.assertEqual(len(self.audit),3)
        self.assertIsNone(self.audit[-1]["retry_seconds"])
        self.assertEqual(self.sleep.call_count,2)

    def test_short_http_body_is_not_a_complete_zero_result(self):
        def short(req, timeout):
            reply = Reply(req.full_url, b'{"hitCount":0}')
            reply.headers["Content-Length"] = "999"
            return reply
        self.open.side_effect = short
        with self.assertRaises(RuntimeError):
            calendar.lookup(self.keys,self.audit.append)
        self.assertEqual(len(self.audit),3)
        self.assertTrue(all(r["response_sha256"] is None for r in self.audit))

    def test_redirected_and_oversized_responses(self):
        self.open.return_value = Reply("https://different.invalid/",b"private article")
        with self.assertRaises(RuntimeError):
            calendar.lookup(self.keys,self.audit.append)
        self.assertEqual(self.audit.pop()["reason"],"unexpected_endpoint")
        with patch.object(calendar,"LIMIT",5),self.assertRaises(RuntimeError):
            self.run_lookup(b"too long")
        self.assertEqual(self.audit.pop()["reason"],"response_too_large")

    def test_broken_audit_never_retries(self):
        self.open.side_effect = TimeoutError()
        def broken(event):
            raise LookupError("audit unavailable")
        with self.assertRaises(LookupError):
            calendar.lookup(self.keys,broken)
        self.assertEqual(self.open.call_count,1)
        self.sleep.assert_not_called()


if __name__ == "__main__":
    unittest.main()
