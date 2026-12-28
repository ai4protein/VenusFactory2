"""Offline intake tests. All response bodies, files and audit events are synthetic."""

from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

import collect


def _hash(s):
    return sha256(s.encode("ascii")).hexdigest()


def _venue(bucket):
    for n in range(1000):
        if int(_hash(f"program-journal-01/demojournal{n}"), 16) % 5 == bucket:
            return f"DEMO-Journal {n}"
    raise AssertionError


def _item(k, date="2026-04-01", bucket=1, **changes):
    number = str(987654300 + k)
    return dict(id=number, pmid=number, source="MED",
                title=f"FictionalTitle Marker-{k}", journalTitle=_venue(bucket),
                doi=f" https://DX.DOI.org/10.5555/SecretAlias-{k} ",
                firstPublicationDate=date, firstIndexDate="2026-11-30",
                hasTMAccessionNumbers="Y") | changes


def _response(rows, count=None, cursor=None):
    obj = dict(hitCount=len(rows) if count is None else count, resultList=dict(result=rows))
    if cursor is not None:
        obj["nextCursorMark"] = cursor
    return json.dumps(obj).encode()


class _Memory:
    """Minimal in-memory path for materialize, save, and receipt replay."""

    def __init__(self, files, name=""):
        self.files, self.name = files, name

    def __truediv__(self, name):
        return _Memory(self.files, name)

    def mkdir(self, **kwargs):
        pass

    def exists(self):
        return self.name in self.files

    def read_bytes(self):
        return self.files[self.name]

    @contextmanager
    def open(self, mode):
        if mode != "xb" or self.exists():
            raise AssertionError("Unexpected file operation")
        with BytesIO() as stream:
            yield stream
            self.files[self.name] = stream.getvalue()


class _Opener:
    def __init__(self, *steps):
        self.steps = iter(steps)
        self.requests = []

    def open(self, request, timeout):
        url = request.full_url
        self.requests.append(url)
        item = next(self.steps)
        if isinstance(item, OSError):
            raise item
        if isinstance(item, tuple):
            code, headers = item
            raise HTTPError(url, code, "FictionalTitle", headers, BytesIO())
        response = BytesIO(item)
        response.code = 200
        response.headers = {"Content-Length": str(len(item))}
        response.geturl = lambda: url
        return response


class CollectTest(unittest.TestCase):
    def test_projection_and_validation(self):
        item = _item(1)
        with patch.object(collect, "project", return_value=[10, 11]) as project:
            row, payload = collect.reduce_row(item, 4)
            project.assert_called_once_with("fictionaltitle marker 1")
            self.assertEqual(payload, [[10, 11], 1])
            journal = item["journalTitle"].replace("-", "").replace(" ", "").lower()
            self.assertEqual(row, dict(i=_hash(item["id"]), t=_hash("fictionaltitle marker 1"),
                                       j=_hash("program-journal-01/" + journal),
                                       d=_hash("10.5555/secretalias-1"), p="2026-04-01",
                                       x="2026-11-30"))
            no_doi, negative = collect.reduce_row(_item(2, doi="", hasTMAccessionNumbers="N"), 4)
            self.assertEqual(no_doi["d"], "")
            self.assertEqual(negative, [[10, 11], 0])
            for changes in (dict(source="other"), dict(pmid="987654333"), dict(id="001", pmid="001"),
                            dict(firstPublicationDate="2026-05-01")):
                with self.assertRaises(ValueError):
                    collect.reduce_row(item | changes, 4)

    def test_exclusions_and_duplicate_chains(self):
        with patch.object(collect, "project", return_value=[]):
            for changes in (dict(title=""), dict(journalTitle=""),
                            dict(firstPublicationDate="2026-04-31"), dict(firstIndexDate=""),
                            dict(firstIndexDate="2026-12-01"), dict(firstIndexDate="20260101")):
                row, payload = collect.reduce_row(_item(1) | changes, 4)
                self.assertIsNone(collect.part(row))
                self.assertIsNone(payload)
            # A title collision in an unused journal removes the fit article.
            # A DOI collision with the same excluded paper removes a later one.
            inputs = [_item(1, "2026-02-01", 0),
                      _item(2, bucket=4, title="fictionaltitle MARKER: 1", doi="doi:10.5555/SecretAlias-3"),
                      _item(3), _item(4), _item(4, bucket=3, doi="", title="Excluded"),
                      _item(5, "2026-03-31", 0, doi=""), _item(6, doi=""),
                      _item(7, "2026-07-31", 2, doi=""), _item(8, "2026-02-28", 1),
                      _item(9, bucket=0)]
            parts = [collect.reduce_row(v, int(v["firstPublicationDate"][5:7]))[0] for v in inputs]
            fit, dev = collect.assign(parts[::-1])
            self.assertEqual(fit, [parts[5]["i"]])
            self.assertEqual(dev, {parts[n]["j"]: [parts[n]["i"]] for n in (6, 7)})

    def test_incomplete_or_inconsistent_pages(self):
        with patch.object(collect, "SIZE", 2):
            cases = [(_response([], 0), 0, None), (_response([_item(1)], 2), 0, None),
                     (_response([_item(1), _item(2)], 3), 0, None),
                     (_response([_item(3)], 3), 2, 4),
                     (_response([_item(1)], True), 0, None),
                     (b'{"error":"FictionalTitle"}', 0, None)]
            for raw, seen, count in cases:
                with self.assertRaises(ValueError):
                    collect.parse(raw, 4, seen, count)

    def test_retry_and_stop(self):
        opener = _Opener((429, {"Retry-After": "3"}), OSError("SecretAlias"),
                         (503, {}), _response([_item(1)]))
        log, delay = [], []
        result = collect.request(opener, 4, 1, "*", 0, None, log.append, delay.append)
        self.assertEqual(result["total"], 1)
        self.assertEqual(delay, [1, 3, 1, 4, 1, 8, 1])
        self.assertEqual([r["state"] for r in log], ["failed"] * 3 + ["ok"])
        self.assertEqual(len(set(opener.requests)), 1)
        for failures in ([(502, {})] * 4, [(429, {"Retry-After": "121"})],
                         [(404, {})], [_response([_item(1, source="unknown")])]):
            failed = _Opener(*failures)
            with self.assertRaisesRegex(RuntimeError, "^Request stopped$"):
                collect.request(failed, 4, 1, "*", 0, None, log.append, delay.append)
            self.assertEqual(len(failed.requests), len(failures))
            self.assertIsNone(log[-1]["retry"])
        self._private(log)

    def _private(self, events):
        report = json.dumps(events).lower()
        for token in ("fictionaltitle", "secretalias", "10.5555", "demo-journal",
                      "98765430", "privatecursor", "https://"):
            self.assertNotIn(token, report)

    def _gather(self, opener):
        root, log = _Memory({}), []
        request = collect.request

        def simulate(*args):
            return request(*args, write=log.append, sleep=lambda _: None)

        with patch.object(collect, "build_opener", return_value=opener), \
                patch.object(collect, "request", side_effect=simulate), \
                patch.object(collect, "audit", side_effect=log.append), patch("builtins.print"):
            result = collect.materialize(root, live=True, ledger=root / "ledger")
        return root.files, log, result

    @patch.object(collect, "SIZE", 2)
    @patch.object(collect, "DATES", {2: 28, 4: 30})
    def test_pages_replay_and_tampering(self):
        opener = _Opener(_response([_item(1, "2026-02-01", 0)]),
                         _response([_item(2, "2026-04-30"), _item(3)], 3, "PrivateCursor+&"),
                         _response([_item(4, "2026-04-12")], 3))
        files, log, original = self._gather(opener)
        self._private(log)
        self.assertEqual([parse_qs(urlsplit(u).query)["cursorMark"][0] for u in opener.requests],
                         ["*", "*", "PrivateCursor+&"])
        requests = [r for r in log if r["stage"] == "request"]
        self.assertEqual([(r["month"], r["page"], r["http"], r["records"], r["request"])
                          for r in requests],
                         [(m, p, 200, count, _hash(url)) for (m, p, count), url in
                          zip([(2, 1, 1), (4, 1, 2), (4, 2, 1)], opener.requests, strict=True)])
        self.assertEqual(original[1], [_hash(_item(1)["id"])])
        self.assertEqual(list(original[2].values()), [[_hash(_item(i)["id"]) for i in (3, 4, 2)]])

        def replay(events, chunks):
            ledger = b"".join(json.dumps(r).encode() + b"\n" for r in events)
            root = _Memory(chunks | {"ledger": ledger})
            with patch.object(collect, "build_opener", side_effect=AssertionError):
                return collect.materialize(root, ledger=root / "ledger")

        # JSON round trips turn the intake's row tuples into lists.
        self.assertEqual(collect.pack(replay(log, files)), collect.pack(original))
        for stage, field, value in (("page", "digest", "0" * 64), ("page", "received", 10),
                                    ("page", "total", 4), ("page", "selection", "bad"),
                                    ("complete", "roster", "bad"), ("complete", "pages", 7)):
            modified = deepcopy(log)
            next(r for r in modified if r["stage"] == stage)[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                replay(modified, files)
        with self.assertRaises(ValueError):
            replay(log, files | {"4-2.json": files["4-2.json"] + b" "})

    @patch.object(collect, "SIZE", 1)
    @patch.object(collect, "DATES", {4: 30})
    def test_cursor_cycle(self):
        opener = _Opener(_response([_item(1)], 2, "*"))
        with self.assertRaises(ValueError):
            self._gather(opener)
        self.assertEqual(len(opener.requests), 1)


if __name__ == "__main__":
    unittest.main()
