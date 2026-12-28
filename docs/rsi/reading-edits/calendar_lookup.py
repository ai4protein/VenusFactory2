"""Read only MED publication dates and journal keys from Europe PMC lite.

No files, credentials or global logging. Each attempted GET emits one audit
event. A response digest is absent when no complete, bounded body was read.
Missing records are not imputed. A title-only key is not an ISSN crosswalk.
"""
from collections.abc import Callable
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
from http.client import HTTPException
import json
import re
import time
import unicodedata
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener


ENDPOINT = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
BATCH = 120
LIMIT = 8 * 1024 * 1024
ATTEMPTS = 3
TRANSIENT = {408, 429, 500, 502, 503, 504}


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class _Invalid(Exception):
    """Only fixed reason codes, never remote strings."""


def _year(value):
    if isinstance(value, str) and re.fullmatch(r"[1-9][0-9]{3}-[0-9]{2}-[0-9]{2}", value):
        try:
            return date.fromisoformat(value).year
        except ValueError:
            pass
    return None


def _journal(row):
    # Lite spells ISSN as journalIssn. Do not guess from article fields.
    issn = row.get("journalIssn")
    if isinstance(issn, str):
        key = re.sub(r"[-\s]", "", issn).upper()
        if re.fullmatch(r"[0-9]{7}[0-9X]", key):
            return "issn:" + key
    title = row.get("journalTitle")
    if isinstance(title, str):
        text = unicodedata.normalize("NFKC", title).casefold()
        key = "".join(c for c in text if c.isalnum())
        if key:
            return "title:" + key
    return None


def _project(raw, batch, event):
    try:
        document = json.loads(raw)
    except (ValueError, RecursionError):
        raise _Invalid("invalid_json") from None
    if not isinstance(document, dict) or document.get("error") or document.get("errorMessage"):
        raise _Invalid("invalid_payload")
    hits = document.get("hitCount")
    if type(hits) is not int or hits < 0:
        raise _Invalid("invalid_count")
    group = document.get("resultList", {})
    rows = group.get("result", []) if isinstance(group, dict) else None
    if not isinstance(rows, list):
        raise _Invalid("invalid_list")
    event.update(hits=hits, received=len(rows))
    if hits != len(rows) or hits > len(batch):
        raise _Invalid("count_mismatch")
    expected, seen, kept = set(batch), set(), {}
    no_date = no_journal = titles = 0
    for row in rows:
        if not isinstance(row, dict) or row.get("source") != "MED":
            raise _Invalid("invalid_source")
        key = row.get("id")
        if type(key) is not str or key not in expected or row.get("pmid", key) != key:
            raise _Invalid("unexpected_record")
        if key in seen:
            raise _Invalid("duplicate_record")
        seen.add(key)
        year = _year(row.get("firstPublicationDate"))
        journal = _journal(row)
        no_date += int(year is None)
        no_journal += int(journal is None)
        if year is not None and journal is not None:
            kept[key] = year, journal
            titles += int(journal.startswith("title:"))
    # Missing-date and missing-journal counts can overlap.
    event.update(absent=len(batch)-len(rows), missing_date=no_date, missing_journal=no_journal,
                 title_fallback=titles, kept=len(kept), missing=len(batch)-len(kept))
    return kept


def _retry_delay(headers, attempt):
    wait = 2 ** attempt
    value = headers.get("Retry-After") if headers else None
    if value:
        try:
            seconds = int(value) if value.isdigit() else parsedate_to_datetime(value).timestamp()-time.time()
            wait = max(wait, seconds)
        except (ValueError, TypeError, OverflowError, OSError):
            pass
    # Stop rather than retry before the service's requested delay.
    return wait if wait <= 60 else None


def _attempt(opener, url, batch, event):
    request = Request(url, headers={"User-Agent": "VenusFactory2-Calendar/1.0",
                      "Accept": "application/json", "Accept-Encoding": "identity"})
    try:
        response = opener.open(request, timeout=60)
    except HTTPError as error:
        response = error
    with response:
        code = response.code
        if type(code) is not int or not 100 <= code <= 599:
            raise _Invalid("invalid_http_status")
        event["http"] = code
        if response.geturl() != url:
            raise _Invalid("unexpected_endpoint")
        raw = response.read(LIMIT+1)
        event["bytes"] = len(raw)
        if len(raw) > LIMIT:
            raise _Invalid("response_too_large")
        size = response.headers.get("Content-Length") if response.headers else None
        if size is not None and int(size) != len(raw):
            raise OSError("Incomplete response")
        event["response_sha256"] = sha256(raw).hexdigest()
        if code != 200:
            event["reason"] = "http_error"
            if code in TRANSIENT:
                event["retry_seconds"] = _retry_delay(response.headers, event["attempt"])
            return None
    return _project(raw, batch, event)


def lookup(ids: list[str], audit: Callable[[dict], None]) -> dict[str, tuple[int, str]]:
    """Return PMID -> (first publication year, normalized journal grouping key).

    Use positive canonical MED identifiers, as in the repository's acquisition
    code. Validate the entire input before any I/O. Successful batches may
    contain fewer matches than requested, but never a truncated result page.
    Audit callback errors propagate immediately and are never retried.
    """
    if (type(ids) is not list or not callable(audit)
            or any(type(v) is not str or not re.fullmatch("[1-9][0-9]{0,8}", v) for v in ids)
            or len(set(ids)) != len(ids)):
        raise ValueError("Invalid calendar lookup input")
    if not ids:
        return {}
    ids = ids.copy()
    opener = build_opener(_NoRedirect())
    output = {}
    for offset in range(0, len(ids), BATCH):
        if offset:
            time.sleep(1)
        batch = ids[offset:offset+BATCH]
        query = "SRC:MED AND EXT_ID:(" + " OR ".join(batch) + ")"
        url = ENDPOINT + "?" + urlencode(dict(query=query, pageSize=len(batch),
                                               resultType="lite", format="json"))
        for attempt in range(1, ATTEMPTS+1):
            event = dict(batch=offset//BATCH+1, attempt=attempt, requested=len(batch),
                         utc=datetime.now(timezone.utc).isoformat(), http=None,
                         status="failed", response_sha256=None, retry_seconds=None)
            try:
                rows = _attempt(opener, url, batch, event)
            except _Invalid as exc:
                event["reason"] = exc.args[0]
                rows = None
            except (OSError, HTTPException):
                event.update(reason="transport", retry_seconds=2 ** attempt)
                rows = None
            except Exception:
                # Never surface remote exception text or a request URL.
                event["reason"] = "unexpected_error"
                rows = None
            if rows is not None:
                event["status"] = "success"
            if attempt == ATTEMPTS:
                event["retry_seconds"] = None
            delay = event["retry_seconds"]
            audit(event)
            if rows is not None:
                output.update(rows)
                break
            if delay is None:
                raise RuntimeError("Calendar lookup failed. See aggregate audit.")
            time.sleep(delay)
    return output
