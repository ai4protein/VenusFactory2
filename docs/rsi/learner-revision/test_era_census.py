"""Independent checks on a public, identifier-free publication census.

validate(report) accepts the decoded public JSON. No private files, model,
network or collection code are used. Running this file tests synthetic cases.
"""

from collections import Counter
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import json
import re
import unittest
from urllib.parse import quote_plus


_PROTOCOL = "56ccaa7fc642a0db4a48580536ec1324575106931202b1e9d21e490dfcc996bc"
_YEARS = range(1980, 1990)
_LIMIT = 9999
_MINIMUM = 20 * 6 * 24
_FIELDS = {"request", "period", "limit", "attempt", "client", "utc"}


def _check(condition, label):
    if not condition:
        raise ValueError(label)


def _natural(n):
    return type(n) is int and n >= 0


def _hash(value):
    return sha256(value.encode("ascii")).hexdigest()


def _digest(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None


def _source(period, limit):
    query = ('("protein"[Title] OR "proteins"[Title]) AND english[la] AND '
             + period + '[dp] AND medline[sb]')
    url = ("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
           "?db=pubmed&tool=VenusFactory2Bibliometrics&retmode=json&term="
           + quote_plus(query) + "&retmax=" + str(limit))
    return _hash(url)


def _empty(period, total):
    # Annual calls request only counts. No raw identifiers are needed to
    # verify these content digests, or the digest of any empty date interval.
    text = json.dumps({"ids": [], "period": period, "total": total},
                      sort_keys=True, separators=(",", ":"))
    return _hash(text + "\n")


class _Ledger:
    def __init__(self, rows):
        _check(type(rows) is list and rows, "missing request ledger")
        self.rows = rows
        self.position = self.restarts = self.splits = 0
        self.last_time = None
        self.done = set()
        self.failure = Counter()
        self.clients = Counter()
        self.retry_counts = Counter()

    def query(self, period, limit):
        ticket = _source(period, limit)
        _check(ticket not in self.done, "duplicate successful request")
        missed = 0
        while True:
            _check(self.position < len(self.rows), "missing required request")
            entry = self.rows[self.position]
            self.position += 1
            _check(type(entry) is dict and _FIELDS <= set(entry), "missing event fields")
            _check(entry["period"] == period and _natural(entry["limit"])
                   and entry["limit"] == limit and entry["request"] == ticket,
                   "unexpected source, period, limit or request order")
            number = entry["attempt"]
            _check(_natural(number) and number == missed % 4 + 1, "retry sequence")
            if number == 1 and missed:
                self.restarts += 1
            client = entry["client"]
            _check(client == "urllib" or (client == "curl" and number in (2, 4)),
                   "unknown client or invalid client order")
            self.clients[client] += 1
            _check(type(entry["utc"]) is str, "timestamp")
            when = datetime.fromisoformat(entry["utc"])
            _check(when.utcoffset() == timedelta() and
                   (self.last_time is None or when-self.last_time > timedelta(milliseconds=500)),
                   "non-UTC, overlapping or excessively frequent requests")
            self.last_time = when
            if "failure" in entry:
                keys = _FIELDS | {"failure", "status"}
                _check(set(entry) in (keys, keys | {"response"}), "invalid failure fields")
                _check("response" not in entry or _digest(entry["response"]),
                       "failed response digest")
                error, status = entry["failure"], entry["status"]
                _check(type(error) is str and re.fullmatch("[A-Za-z_][A-Za-z_0-9]{0,63}", error),
                       "invalid failure kind")
                _check(status is None or (_natural(status) and 300 <= status <= 599
                       and status not in (401, 403, 404)), "non-retryable or invalid status")
                self.failure[error] += 1
                missed += 1
                continue
            _check(set(entry) == _FIELDS | {"response", "content", "count"},
                   "invalid success fields")
            n = entry["count"]
            _check(_natural(n) and _digest(entry["content"]) and _digest(entry["response"]),
                   "invalid count or digest")
            if not limit or not n:
                _check(entry["content"] == _empty(period, n), "count-only content mismatch")
            self.retry_counts[missed] += 1
            self.done.add(ticket)
            return n

    def interval(self, first, last):
        period = first.strftime("%Y/%m/%d") + ":" + last.strftime("%Y/%m/%d")
        count = self.query(period, _LIMIT)
        if count <= _LIMIT:
            return count
        _check(first != last, "overfull single day")
        self.splits += 1
        half = first + timedelta(days=(last-first).days // 2)
        a = self.interval(first, half)
        b = self.interval(half + timedelta(days=1), last)
        # A publication may be returned on both sides of a date boundary.
        _check(max(a, b) <= count <= a+b, "impossible split union")
        return count

    def year(self, year, record):
        _check(type(record) is dict and set(record) ==
               {"size", "roster", "duplicates_within_year", "excluded_multiple_years"},
               "invalid annual summary")
        n = self.query(str(year), 0)
        _check(_natural(record["size"]) and record["size"] == n and _digest(record["roster"]),
               "annual count or roster digest")
        if n == 0:
            _check(record["roster"] == _hash("[]\n"), "empty roster digest")
        starts = [date(year, month, 1) for month in range(1, 13)] + [date(year+1, 1, 1)]
        months = [self.interval(a, b-timedelta(days=1)) for a, b in zip(starts, starts[1:])]
        duplicates = record["duplicates_within_year"]
        _check(_natural(duplicates) and max(months) <= n and sum(months) == n+duplicates,
               "inconsistent monthly and annual membership")
        excluded = record["excluded_multiple_years"]
        _check(_natural(excluded) and excluded <= n, "invalid annual cross-year exclusion")
        return n, excluded


def validate(report):
    """Check internal consistency and return support bounds before history filtering.

    The public ledger does not identify actual set intersections, omitted
    requests, server provenance or true historical overlap. A passing upper
    bound cannot release metadata or authorize any access to outcomes.
    """
    _check(type(report) is dict and set(report) ==
           {"protocol", "annual", "unique", "observations", "multiple", "requests"},
           "unexpected census fields")
    _check(report["protocol"] == _PROTOCOL, "protocol mismatch")
    annual = report["annual"]
    _check(type(annual) is dict and set(annual) == set(map(str, _YEARS)), "years mismatch")
    log = _Ledger(report["requests"])
    years = {y: log.year(y, annual[str(y)]) for y in _YEARS}
    _check(log.position == len(log.rows) and len(log.done) == 130 + 2*log.splits,
           "unmatched or incomplete request ledger")
    total, unique, multiple = (report[k] for k in ("observations", "unique", "multiple"))
    _check(all(_natural(x) for x in (total, unique, multiple)) and multiple <= unique <= total
           and total == sum(n for n, _ in years.values()), "census count")
    excluded = sum(k for _, k in years.values())
    _check(total-excluded == unique-multiple and 2*multiple <= excluded <= 10*multiple
           and all(k <= multiple and n <= unique for n, k in years.values()),
           "impossible cross-year multiplicities")
    periods = {}
    for first in (1980, 1985):
        part = [years[y] for y in range(first, first+5)]
        left = sum(n-k for n, k in part)
        periods[f"{first}-{first+4}"] = dict(
            observations=sum(n for n, _ in part), excluded=sum(k for _, k in part),
            after_multiple=left, shortfall=max(0, _MINIMUM-left))
    failures = sum(log.failure.values())
    successes = len(log.done)
    retries = log.position-successes
    _check(retries == failures == sum(k*n for k, n in log.retry_counts.items()),
           "retry arithmetic")
    return dict(attempts=log.position, successes=successes, failures=failures, retries=retries,
                recovered=successes-log.retry_counts[0], restarts=log.restarts,
                attempts_before_restarts=4*log.restarts, retries_within_runs=retries-log.restarts,
                failure_counts=dict(log.failure), clients=dict(log.clients), splits=log.splits,
                retries_per_request_histogram={str(k): v for k, v in sorted(log.retry_counts.items())},
                observations=total, unique=unique, multiple=multiple, after_multiple=unique-multiple,
                years=len(years), required_per_period=_MINIMUM, periods=periods,
                stop_before_metadata=any(p["shortfall"] for p in periods.values()))


def _synthetic(monthly=100, failures=0):
    """Produce a complete invented census. No article identifiers are generated."""
    import calendar
    from urllib.parse import urlencode

    records, attempts = {}, []

    def record(term, count, max_rows, retry=0):
        url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?" + urlencode(
            dict(db="pubmed", tool="VenusFactory2Bibliometrics", retmode="json",
                 term='("protein"[Title] OR "proteins"[Title]) AND english[la] AND '
                      + term + '[dp] AND medline[sb]', retmax=max_rows))
        for i in range(retry+1):
            stamp = datetime(2025, 1, 1, tzinfo=timezone.utc) + timedelta(minutes=len(attempts))
            row = dict(period=term, limit=max_rows, request=_hash(url), attempt=1+i%4,
                       utc=stamp.isoformat(), client="curl" if i % 2 else "urllib")
            if i != retry:
                row.update(failure="HTTPError", status=502)
            else:
                content = _hash("synthetic "+term) if max_rows and count else _empty(term, count)
                row.update(response=_hash("response "+term), count=count, content=content)
            attempts.append(row)

    for y in range(1980, 1990):
        limits = [monthly]*12
        if y == 1980:
            limits[0] = 25000
        duplicate = int(y == 1981)
        n = sum(limits) - duplicate
        record(str(y), n, 0)
        for m, count in enumerate(limits, 1):
            prefix = f"{y}/{m:02d}/"
            last = calendar.monthrange(y, m)[1]
            record(prefix+"01:"+prefix+str(last), count, 9999)
            if (y, m) == (1980, 1):
                record("1980/01/01:1980/01/16", 16000, 9999)
                record("1980/01/01:1980/01/08", 8100, 9999, failures)
                record("1980/01/09:1980/01/16", 8000, 9999)
                record("1980/01/17:1980/01/31", 9100, 9999)
        records[str(y)] = dict(size=n, duplicates_within_year=duplicate,
                               excluded_multiple_years=int(y in (1980, 1982, 1985)),
                               roster=_hash(f"roster {y}"))
    n = sum(r["size"] for r in records.values())
    return dict(protocol=_PROTOCOL, annual=records, observations=n, unique=n-2, multiple=1,
                requests=attempts)


class PublicChecks(unittest.TestCase):
    def test_nested_split_retries_and_restart(self):
        for failed in (0, 1, 3, 4, 5, 8):
            with self.subTest(failed=failed):
                out = validate(_synthetic(failures=failed))
                self.assertEqual(out["splits"], 2)
                self.assertEqual(out["attempts"], 134+failed)
                self.assertEqual(out["successes"], 134)
                self.assertEqual(out["recovered"], int(failed > 0))
                self.assertEqual(out["retries"], failed)
                self.assertEqual(out["restarts"], failed//4)
                self.assertEqual(out["attempts_before_restarts"], 4*(failed//4))
                self.assertFalse(out["stop_before_metadata"])

    def test_stop_bound_excludes_all_cross_year_occurrences(self):
        out = validate(_synthetic(monthly=48))
        later = out["periods"]["1985-1989"]
        self.assertEqual(later, dict(observations=2880, excluded=1, after_multiple=2879, shortfall=1))
        self.assertTrue(out["stop_before_metadata"])
        self.assertEqual(out["after_multiple"], out["observations"]-3)
        self.assertFalse(validate(_synthetic(monthly=49))["stop_before_metadata"])

    def test_duplicate_or_missing_success(self):
        for i in (0, 2, 4, 50, -1):
            with self.subTest(i=i):
                data = _synthetic()
                del data["requests"][i]
                with self.assertRaises(ValueError):
                    validate(data)
                data = _synthetic()
                data["requests"].insert(i, data["requests"][i].copy())
                with self.assertRaises(ValueError):
                    validate(data)

    def test_wrong_source_ordinals_and_retry(self):
        for index, attr, value in (
                (0, "request", "0"*64), (0, "limit", False), (0, "content", "f"*64),
                (1, "limit", 10000), (1, "response", "a"*63), (2, "count", 25001),
                (3, "attempt", True), (3, "status", 403), (4, "attempt", 1),
                (4, "client", "other"), (5, "failure", "not a class"),
                (7, "attempt", 5), (7, "response", "wrong"), (8, "count", 200),
                (9, "utc", "2025-01-01T00:08:00.400000+00:00"),
                (9, "utc", "2025-01-01T08:09:00+08:00"), (10, "count", -1)):
            with self.subTest(index=index, attr=attr):
                data = _synthetic(failures=5)
                data["requests"][index][attr] = value
                with self.assertRaises(ValueError):
                    validate(data)

    def test_calendar_and_single_day_limit(self):
        data = _synthetic()
        feb = next(x for x in data["requests"] if x["period"].startswith("1980/02"))
        feb["period"] = "1980/02/01:1980/02/28"
        feb["request"] = _source(feb["period"], 9999)
        with self.assertRaises(ValueError):
            validate(data)
        data = _synthetic()
        # Force a chain of complete but still overfull requests down to one day.
        first = data["requests"][:3]
        for d in (8, 4, 2, 1):
            term = f"1980/01/01:1980/01/{d:02d}"
            stamp = datetime(2025, 1, 1, tzinfo=timezone.utc) + timedelta(minutes=len(first))
            first.append(dict(first[-1], period=term, request=_source(term, 9999),
                              count=10000, utc=stamp.isoformat()))
        data["requests"] = first
        with self.assertRaisesRegex(ValueError, "overfull single day"):
            validate(data)

    def test_inconsistent_summary(self):
        for key, value in (("unique", True), ("multiple", 2), ("observations", 0),
                           ("protocol", "0"*64)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate(dict(_synthetic(), **{key: value}))
        for field, value in (("duplicates_within_year", 0), ("excluded_multiple_years", -1),
                             ("size", 1200), ("roster", "x"*64)):
            data = _synthetic()
            data["annual"]["1981"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate(data)
        data = _synthetic()
        data["annual"]["1980"]["excluded_multiple_years"] = 2
        data["annual"]["1982"]["excluded_multiple_years"] = 0
        with self.assertRaisesRegex(ValueError, "multiplicities"):
            validate(data)
        data = _synthetic()
        del data["annual"]["1985"]
        with self.assertRaises(ValueError):
            validate(data)


if __name__ == "__main__":
    unittest.main()
