"""
KEGG REST API base client. Academic use only.
Base URL: https://rest.kegg.jp/

Skill and reference (for Agent): src/agent/skills/kegg/
  - SKILL.md
  - references/kegg_reference.md
"""
from http.client import HTTPException
import re
import urllib.error
import urllib.parse
import urllib.request
from typing import List, Optional, Union

BASE_URL = "https://rest.kegg.jp/"


def _join_ids(entry_id: Union[str, List[str]]) -> str:
    """Format one or multiple entry IDs for URL (max 10; + separated)."""
    if isinstance(entry_id, list):
        return "+".join(str(x).strip() for x in entry_id[:10])
    return str(entry_id).strip()


class KeggRequestError(RuntimeError):
    """Safe message for the query and download JSON error envelopes."""


def _validate_text(operation: str, body: bytes, mime: str) -> str:
    # Never turn an error page, incomplete response or binary file into a record.
    if mime in ("text/html", "application/xhtml+xml"):
        raise KeggRequestError("KEGG returned an HTML page instead of data.")
    try:
        text = body.decode("utf-8-sig")
    except UnicodeError:
        raise KeggRequestError("KEGG returned a non-text response.") from None
    prefix = text[:1024].lstrip().lower()
    if prefix.startswith(("<!doctype html", "<html", "error:", "url error:", "http ")) or "\x00" in text:
        raise KeggRequestError("KEGG returned invalid data.")
    # Some databases report the entry count without the word "Release".
    if operation == "info" and "release" not in prefix and not re.search(r"\b[\d,]+\s+entr(?:y|ies)\b", prefix):
        raise KeggRequestError("KEGG returned incomplete database information.")
    if operation == "get" and not text.strip():
        raise KeggRequestError("KEGG returned an empty entry.")
    # No matches is a valid outcome for a successful search.
    if operation in {"list", "find", "conv", "link"}:
        if any(line.strip() and "\t" not in line for line in text.splitlines()):
            raise KeggRequestError("KEGG returned an invalid table.")
    return text


def _http_error(status: int) -> KeggRequestError:
    if status == 429:
        return KeggRequestError("KEGG rate limit reached (HTTP 429). Please retry later.")
    return KeggRequestError(f"KEGG request failed (HTTP {status}).")


def _fetch(operation: str, *path_parts: str, query_params: Optional[dict] = None) -> tuple[bytes, str]:
    path = "/".join(urllib.parse.quote(str(p), safe="+:") for p in path_parts if p is not None and str(p))
    url = urllib.parse.urljoin(BASE_URL, f"{operation}/{path}")
    if query_params:
        url += "?" + urllib.parse.urlencode(query_params)
    try:
        with urllib.request.urlopen(url, timeout=60) as resp:
            if resp.status != 200:
                raise _http_error(resp.status)
            mime = resp.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
            body = resp.read()
    except urllib.error.HTTPError as exc:
        exc.close()
        raise _http_error(exc.code) from None
    except (OSError, HTTPException) as exc:
        if isinstance(getattr(exc, "reason", exc), TimeoutError):
            raise KeggRequestError("KEGG request timed out. Please retry later.") from None
        raise KeggRequestError("KEGG service unavailable. Please retry later.") from None
    return body, mime


def kegg_request(operation: str, *path_parts: str, query_params: Optional[dict] = None) -> str:
    """Return KEGG text or raise before callers can open an output path."""
    body, mime = _fetch(operation, *path_parts, query_params=query_params)
    return _validate_text(operation, body, mime)


def kegg_png(entry_id: str) -> bytes:
    """Verify the binary response in memory, preserving the provider's exact bytes."""
    from io import BytesIO
    from PIL import Image

    body, mime = _fetch("get", entry_id, "image")
    if mime not in {"image/png", "application/octet-stream", ""} or not body.endswith(b"IEND\xaeB\x60\x82"):
        raise KeggRequestError("KEGG returned an invalid PNG response.")
    try:
        with Image.open(BytesIO(body), formats=["PNG"]) as image:
            image.verify()
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        raise KeggRequestError("KEGG returned an invalid PNG response.") from None
    return body
