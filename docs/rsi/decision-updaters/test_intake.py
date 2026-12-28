"""Fictional responses and an entirely in-memory intake and receipt store."""

from contextlib import contextmanager
from copy import deepcopy
from datetime import date, timedelta
from hashlib import sha256
from io import BytesIO
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

import intake


SPAN = date(2009, 1, 1), date(2009, 1, 2), date(2009, 1, 1), date(2010, 12, 31)


def _sha(text):
    return sha256(text.encode("ascii")).hexdigest()


def _article(n, group=1, **changes):
    key = str(876543210 + n)
    for k in range(10000):
        issn = f"{k:07d}x"
        if int(_sha("adapt-issn/" + issn), 16) % 8 == group:
            break
    else:
        raise AssertionError("No synthetic ISSN")
    return dict(id=key, pmid=key, source="MED", title=f"FictionalTitle, Entry-{n}",
                doi=f" https://dx.doi.org/10.5555/SecretAlias.{n} ", pmcid=f" PMC99980{n} ",
                journalIssn=issn[:4] + "-" + issn[4:].upper(), isOpenAccess="N",
                firstPublicationDate="2009-01-01", firstIndexDate="2009-12-31",
                hasLabsLinks="N", hasDbCrossReferences="Y", hasReferences="Y") | changes


class _NoThird(dict):
    def __getitem__(self, key):
        if key == "hasReferences":
            raise AssertionError("Accessed restricted flag")
        return super().__getitem__(key)

    def get(self, key, default=None):
        return self[key] if key in self else default


def _body(items, count=None):
    return json.dumps(dict(hitCount=len(items) if count is None else count,
                           resultList=dict(result=items))).encode()


def _sequence():
    # Two oversized nodes, followed by the two indexing halves and day two.
    return [_body([{}, {}], 4), _body([{}, {}], 3),
            _body([_article(1, 0), _article(2)]),
            _body([_article(3, firstIndexDate="2010-01-01")]),
            _body([_article(4, firstPublicationDate="2009-01-02")])]


class _File:
    def __init__(self, store, key=""):
        self.store, self.key = store, key

    def __truediv__(self, name):
        return _File(self.store, name)

    def mkdir(self, **kwargs):
        pass

    def exists(self):
        return self.key in self.store

    def read_bytes(self):
        return self.store[self.key]

    @contextmanager
    def open(self, mode):
        if mode != "xb" or self.exists():
            raise AssertionError("Unexpected write")
        with BytesIO() as stream:
            yield stream
            self.store[self.key] = stream.getvalue()


class _Script:
    def __init__(self, sequence):
        self.steps = iter(sequence)
        self.urls = []

    def open(self, request, timeout):
        url = request.full_url
        self.urls.append(url)
        step = next(self.steps)
        if isinstance(step, int):
            raise HTTPError(url, step, "SecretAlias", {}, BytesIO())
        if isinstance(step, OSError):
            raise step
        reply = BytesIO(step)
        reply.code = 200
        reply.headers = {"Content-Length": str(len(step))}
        reply.geturl = lambda: url
        return reply


class IntakeTest(unittest.TestCase):
    def setUp(self):
        self.store = {}
        self.folder = _File(self.store)
        self.ledger = self.folder / "ledger"
        self.enterContext(patch.object(intake, "LEDGER", self.ledger))
        self.enterContext(patch.object(intake, "SIZE", 2))
        self.enterContext(patch.object(intake, "EXPECTED", 4))
        self.enterContext(patch.object(intake, "audit", side_effect=AssertionError))
        self.enterContext(patch.object(intake, "write", self._write))

    def _write(self, event):
        self.store["ledger"] = self.store.get("ledger", b"") + intake.pack(event) + b"\n"

    def _events(self):
        return [json.loads(row) for row in self.ledger.read_bytes().splitlines()]

    def _run(self, steps):
        self.opener = _Script(steps)
        fetch = intake.fetch

        def offline(*args):
            return fetch(*args, log=self._write, sleep=lambda _: None)

        with patch.object(intake, "build_opener", return_value=self.opener), \
                patch.object(intake, "fetch", side_effect=offline), \
                patch.object(intake, "spans", return_value=[SPAN]), patch("builtins.print"):
            return intake.retrieve(self.folder, live=True, ledger=self.ledger)

    def _replay(self, log, changes=None):
        raw = b"".join(intake.pack(r) + b"\n" for r in log)
        folder = _File(self.store | {"ledger": raw} | (changes or {}))
        with patch.object(intake, "build_opener", side_effect=AssertionError), \
                patch.object(intake, "write", side_effect=AssertionError), \
                patch.object(intake, "spans", return_value=[SPAN]):
            return intake.retrieve(folder, ledger=folder / "ledger")

    def test_hashes_and_flag_firewall(self):
        with patch.object(intake, "project", return_value=([23], [42])) as project:
            for group in range(1, 5):
                item = _NoThird(_article(1, group))
                row, payload = intake.reduce_row(item, SPAN)
                project.assert_called_with("fictionaltitle entry 1")
                self.assertEqual(payload, [[23], [0, 1]])
                issn = item["journalIssn"].lower().replace("-", "")
                self.assertEqual(row, dict(i=_sha(item["id"]), t=_sha("fictionaltitle entry 1"),
                                           d=_sha("10.5555/secretalias.1"), c=_sha("pmc999801"),
                                           j=_sha("adapt-issn/" + issn), p="2009-01-01",
                                           x="2009-12-31", ok=True))
            self.assertEqual(intake.reduce_row(_article(1, 0), SPAN)[1], [[23], [0, 1, 1]])
            self.assertIsNone(intake.reduce_row(_article(1, 5), SPAN)[1])
            self.assertIsNone(intake.reduce_row(_article(1, hasLabsLinks="?"), SPAN)[1][1][0])
        pair = [_article(2, hasReferences=v) for v in ("Y", "N")]
        self.assertEqual(*(intake.parse(_body([a]), SPAN) for a in pair))

    def test_exclusions_and_cross_group_aliases(self):
        for fields in (dict(title="A Protein."), dict(title="PROTEINS!"), dict(title=""),
                       dict(journalIssn="bad"), dict(firstIndexDate="2009-02-29"),
                       dict(firstPublicationDate=""), dict(isOpenAccess="Y")):
            self.assertIsNone(intake.reduce_row(_NoThird(_article(1, **fields)), SPAN)[1])
        first = _article(1, 0)
        for aliases in (dict(id=first["id"], pmid=first["id"]),
                        dict(title="fictionaltitle ENTRY 1"), dict(doi="DOI:10.5555/secretalias.1"),
                        dict(pmcid="pmc999801")):
            other = _article(2, 7, isOpenAccess="Y", **aliases)
            rows = [intake.reduce_row(a, SPAN)[0] for a in [first, other]]
            self.assertEqual(intake.assign(rows), ([], {}))
        kept = [intake.reduce_row(_article(i, doi="", pmcid=""), SPAN)[0] for i in (5, 6)]
        self.assertEqual(sum(map(len, intake.assign(kept)[1].values())), 2)

    def test_calendar_and_reconciliation(self):
        for item in (_article(1,firstPublicationDate="2009-01-15"),
                     _article(2,firstIndexDate="2011-01-01")):
            bad,payload = intake.reduce_row(item,SPAN)
            self.assertFalse(bad["ok"])
            self.assertIsNone(payload)
            self.assertTrue(bad["i"] and bad["t"])
        spans = list(intake.spans())
        self.assertEqual(len(spans), 73)
        start = date(2009, 1, 1)
        for a, b, c, d in spans:
            self.assertEqual((a, b, c, d), (start, start + timedelta(4), *SPAN[2:]))
            start = b + timedelta(1)
        self.assertEqual(start, date(2010, 1, 1))
        first, second = intake.split(SPAN)
        self.assertEqual(first[:2], (SPAN[0], SPAN[0]))
        self.assertEqual(second[:2], (SPAN[1], SPAN[1]))
        left, right = intake.split(first)
        self.assertEqual((left[3], right[2]), (date(2009, 12, 31), date(2010, 1, 1)))
        with self.assertRaises(ValueError):
            intake.split((SPAN[0],) * 4)
        with patch.object(intake, "spans", return_value=[SPAN]):
            for counts in ([4, 2, 1], [3, 1, 2], [True], [-1]):
                seq = iter(counts)
                with self.assertRaises(ValueError):
                    intake.walk(lambda *_: next(seq))
            seq = iter([4, 0, 4, 2, 2])
            self.assertEqual(intake.walk(lambda *_: next(seq)), 5)

    def test_parse_errors_and_empty_leaf(self):
        self.assertEqual(intake.parse(b'{"hitCount":0,"resultList":{}}', SPAN),
                         dict(total=0, rows=[]))
        self.assertEqual(intake.parse(_body([{}, {}], 3), SPAN), dict(total=3, rows=[]))
        bad = [_body([], True), _body([], -1), _body([{}], 3), _body([{}], 0),
               b'{"errorMessage":"SecretAlias"}']
        for fields in (dict(source="bad"), dict(pmid="007"), dict(id="01", pmid="01")):
            bad.append(_body([_article(1, **fields)]))
        for fields in (dict(firstIndexDate="2011-01-01"),dict(firstPublicationDate="2009-01-03")):
            block = intake.parse(_body([_article(1,**fields)]),SPAN)
            self.assertEqual(block["total"],1)
            row,payload = block["rows"][0]
            self.assertFalse(row["ok"])
            self.assertIsNone(payload)
        for raw in bad:
            with self.assertRaises(ValueError):
                intake.parse(raw, SPAN)

    def test_failed_attempts_resume_and_redaction(self):
        with self.assertRaisesRegex(RuntimeError, "^Request stopped$"):
            self._run(_sequence()[:2] + [503, OSError("FictionalTitle"), 404])
        self.assertEqual([r["retry"] for r in self._events() if r["state"] == "failed"],
                         [2, 4, None])
        self.assertNotIn("slice-3.json", self.store)
        self._write(dict(stage="stopped", state="failed", kind="RuntimeError"))
        saved = self.store.copy()
        original = self._run(_sequence()[2:])
        self.assertEqual(len(self.opener.urls), 3)
        self.assertTrue(self.ledger.read_bytes().startswith(saved["ledger"]))
        self.assertEqual(saved["slice-2.json"], self.store["slice-2.json"])
        self.assertEqual(len(original[0]), 4)
        self.assertEqual(list(map(len, (original[1], original[2]))), [1, 1])
        self.assertEqual([len(payload[1]) for _, payload in original[0]], [3, 2, 2, 2])
        self.assertEqual(intake.pack(self._replay(self._events())), intake.pack(original))
        with self.assertRaises(ValueError):
            self._run([])
        with self.assertRaises(RuntimeError):
            intake.fetch(_Script([_body([], "SecretAlias")]), SPAN, 1,
                         log=self._write, sleep=lambda _: None)
        for token in (b"secretalias", b"fictionaltitle", b"87654321", b"10.5555",
                      b"pmc99980", b"https://", b"hasreferences"):
            self.assertNotIn(token, self.ledger.read_bytes().lower())

    def test_audit_binding_and_tampering(self):
        self._run(_sequence())
        log = self._events()
        self.assertEqual(len(intake.paired(log)), 5)
        for url, row in zip(self.opener.urls, log[0:10:2], strict=True):
            self.assertEqual(row["request"], _sha(url))
            self.assertEqual(parse_qs(urlsplit(url).query)["pageSize"], ["2"])
        for bad in (log[1:], log[:1], log[:-1], log + log[-1:], log[2:4] + log[:2] + log[4:]):
            with self.assertRaises(ValueError):
                self._replay(bad)
        for i, key, value in ((0, "http", 500), (0, "request", "bad"), (1, "state", "failed"),
                              (1, "total", 5), (1, "digest", "bad"), (-1, "roster", "bad"),
                              (-1, "training", 4), (-1, "records", 7)):
            altered = deepcopy(log)
            altered[i][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                self._replay(altered)
        altered = deepcopy(log)
        altered[0]["request"] = altered[1]["request"] = "bad"
        with self.assertRaises(ValueError):
            self._replay(altered)
        with self.assertRaises(ValueError):
            self._replay(log, {"slice-1.json": self.store["slice-1.json"] + b" "})


if __name__ == "__main__":
    unittest.main()
