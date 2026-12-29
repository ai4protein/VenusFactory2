"""
arXiv search via the official API (https://export.arxiv.org/api/query).
No LangChain dependency; returns list of dicts compatible with literature_search.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any, List
from xml.etree import ElementTree as ET

import requests

try:
    from .response_utils import element_text as _text
    from .response_utils import error_response, query_success_response
except ImportError:
    _dir = Path(__file__).resolve().parent
    if _dir.name == "deepsearch" and str(_dir.parents[3]) not in sys.path:
        sys.path.insert(0, str(_dir.parents[3]))
    from mcp_tools.tools.search.deepsearch.response_utils import element_text as _text
    from mcp_tools.tools.search.deepsearch.response_utils import error_response, query_success_response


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
    resp = requests.get(
        "https://export.arxiv.org/api/query",
        params={
            "search_query": f"all:{query}",
            "start": 0,
            "max_results": max_results,
            "sortBy": "relevance",
            "sortOrder": "descending",
        },
        timeout=15,
    )
    resp.raise_for_status()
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

