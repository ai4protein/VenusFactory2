"""
arXiv search via the official API (https://export.arxiv.org/api/query).
No LangChain dependency; returns list of dicts compatible with literature_search.
"""
from __future__ import annotations

import json
import os
import sqlite3
import sys
import time
from contextlib import closing
from pathlib import Path
from typing import Any, List
from xml.etree import ElementTree as ET

import requests

try:
    from .response_utils import element_text as _text
    from .response_utils import error_response, query_success_response, retry_after_seconds
except ImportError:
    _dir = Path(__file__).resolve().parent
    if _dir.name == "deepsearch" and str(_dir.parents[3]) not in sys.path:
        sys.path.insert(0, str(_dir.parents[3]))
    from mcp_tools.tools.search.deepsearch.response_utils import element_text as _text
    from mcp_tools.tools.search.deepsearch.response_utils import error_response, query_success_response, retry_after_seconds


ATOM_NS = "http://www.w3.org/2005/Atom"


def _tag(name: str) -> str:
    return f"{{{ATOM_NS}}}{name}"


def _arxiv_search(
    query: str,
    max_results: int = 5,
    max_content_length: int = 10000,
) -> List[dict[str, Any]]:
    """Legacy list API used by multi-source aggregators."""
    try:
        return _lookup_arxiv(query, max_results, max_content_length)
    except Exception:
        return []


class _RateLimited(RuntimeError):
    """A provider wait is active. There is no evidence of an empty search."""


def _rate_directory() -> Path:
    explicit = os.getenv("VENUS_ARXIV_RATE_DIR")
    if explicit:
        return Path(explicit)
    configured = os.getenv("VENUS_RUNTIME_ROOT")
    root = Path(configured) if configured else Path.home() / ".cache" / "venusfactory"
    if root.name in {"local", "online"} and root.parent.name == "runtime":
        root = root.parent
    return root / "rate-limits"


def _request(params):
    """Serialize requests across workers sharing this directory.

    https://info.arxiv.org/help/api/tou.html specifies one connection and
    three seconds between requests. This dedicated lock never holds the job
    queue. Only the next permitted start time is stored.
    """
    directory = _rate_directory()
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(sqlite3.connect(directory / "arxiv.db", timeout=45)) as gate:
        gate.execute("BEGIN IMMEDIATE")
        gate.execute("CREATE TABLE IF NOT EXISTS schedule (slot INTEGER PRIMARY KEY, available REAL NOT NULL)")
        row = gate.execute("SELECT available FROM schedule WHERE slot=1").fetchone()
        if row:
            delay = row[0] - time.time()
            if delay > 3:
                raise _RateLimited()
            if delay > 0:
                time.sleep(delay)
        available = time.time() + 3
        try:
            reply = requests.get(
                "https://export.arxiv.org/api/query", params=params, timeout=(6, 30),
                headers={"User-Agent": "VenusFactory2 (https://venusfactory.bio)"}, allow_redirects=False,
            )
            if reply.status_code == 429:
                wait = retry_after_seconds(reply.headers.get("Retry-After"))
                available = max(available, time.time() + (wait if wait is not None else 3))
                raise _RateLimited()
            reply.raise_for_status()
            if reply.status_code in (301, 302, 303, 307, 308):
                raise ValueError("Unexpected arXiv response")
            return reply
        finally:
            gate.execute("INSERT OR REPLACE INTO schedule VALUES (1, ?)", (available,))
            gate.commit()


def _lookup_arxiv(
    query: str,
    max_results: int = 5,
    max_content_length: int = 10000,
) -> List[dict[str, Any]]:
    """
    Search arXiv using the official export API.

    Args:
        query: Search query string.
        max_results: Maximum number of results to return.
        max_content_length: Max length for abstract text (truncate if longer).

    Returns:
        List of dicts with keys: source, title, url, authors, published, abstract.
        Compatible with literature_search (used as item.metadata or as plain dict).
    """
    if max_results < 1 or max_content_length < 0:
        raise ValueError("Invalid search limits")
    resp = _request({
        "search_query": f"all:{query}",
        "start": 0,
        "max_results": max_results,
        "sortBy": "relevance",
        "sortOrder": "descending",
    })
    root = ET.fromstring(resp.content)
    if root.tag != _tag("feed"):
        raise ValueError("Unexpected arXiv document")

    entries = root.findall(_tag("entry"))
    total = (root.findtext("{*}totalResults") or "").strip()
    if total and (not total.isdecimal() or bool(int(total)) != bool(entries)):
        raise ValueError("Inconsistent arXiv result count")
    seen = set()
    out: List[dict[str, Any]] = []
    for entry in entries:
        entry_id = (entry.findtext(_tag("id")) or "").strip()
        if entry_id.partition("#")[0] in {
            "http://arxiv.org/api/errors", "https://arxiv.org/api/errors"
        }:
            raise ValueError("arXiv returned an error entry")
        title = _text(entry.find(_tag("title")))
        if not title:
            continue
        abstract = _text(entry.find(_tag("summary")))
        published = (entry.findtext(_tag("published")) or "").strip()
        if max_content_length:
            abstract = abstract[:max_content_length]

        authors: List[str] = []
        for author in entry.findall(_tag("author")):
            name_el = author.find(_tag("name"))
            if name_el is not None and name_el.text:
                authors.append(name_el.text.strip())

        pdf_url = ""
        for link in entry.findall(_tag("link")):
            if link.get("title") == "pdf":
                pdf_url = link.get("href", "")
                break
        url = pdf_url or entry_id
        key = entry_id or url
        if key:
            if key in seen:
                continue
            seen.add(key)

        out.append({
            "source": "arxiv",
            "title": title,
            "url": url,
            "authors": authors,
            "published": published,
            "published_date": published,
            "abstract": abstract,
        })
    if entries and not out:
        raise ValueError("No usable arXiv entries")
    if total and int(total) < len(out):
        raise ValueError("arXiv total excludes returned entries")
    return out[:max_results]


def query_arxiv(
    query: str,
    max_results: int = 5,
    max_content_length: int = 10000,
) -> str:
    """
    Query arXiv using the official export API.
    Returns rich JSON: status, content, execution_context.
    """
    t0 = time.perf_counter()
    try:
        results = _lookup_arxiv(query, max_results, max_content_length)
        payload = {"query": query, "count": len(results), "results": results}
        content = json.dumps(payload, ensure_ascii=False)
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        return query_success_response(content, query_time_ms=elapsed_ms, source="arxiv")
    except requests.Timeout:
        return error_response(
            "QueryError", "The arXiv search timed out.",
            suggestion="Retry later or choose another literature source.", code="source_timeout",
        )
    except _RateLimited:
        return error_response(
            "QueryError", "arXiv is temporarily rate limited.",
            suggestion="Retry later or choose another literature source.", code="rate_limited",
        )
    except Exception:
        return error_response(
            "QueryError", "The arXiv search could not be completed.",
            suggestion="Check the search parameters or arXiv API status.",
        )


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="arXiv literature search")
    parser.add_argument("--query", type=str, default="protein structure prediction", help="Search query")
    parser.add_argument("--max_results", type=int, default=5, help="Max results")
    args = parser.parse_args()

    print(f"=== query_arxiv(query='{args.query}', max_results={args.max_results}) ===")
    res = query_arxiv(args.query, max_results=args.max_results)
    print(res)
