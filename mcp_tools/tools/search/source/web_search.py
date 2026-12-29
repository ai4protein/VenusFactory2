"""
Web search: DuckDuckGo, Tavily.
CLI: python mcp_tools/tools/search/source/web_search.py --query "..." [--max_results 5] [--source duckduckgo,tavily]
"""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

if not __package__ and str(Path(__file__).resolve().parents[4]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from mcp_tools.tools.search.deepsearch.duckduckgo_search import _duckduckgo_search
from mcp_tools.tools.search.deepsearch.tavily_search import _tavily_search
from mcp_tools.tools.search.provider_status import provider_failed


def _entries(data):
    """Decode the DuckDuckGo JSON list or a legacy provider's document list."""
    if isinstance(data, (str, bytes, bytearray)):
        data = json.loads(data)
    if isinstance(data, dict):
        if provider_failed(data):
            return []
        data = data.get("results")
    return data if isinstance(data, list) else []


def _reference(item):
    if isinstance(item, dict):
        if provider_failed(item):
            return None
        metadata = item.get("metadata")
        if not isinstance(metadata, dict):
            metadata = item
        content = item.get("page_content", "")
    else:
        metadata = getattr(item, "metadata", None)
        content = getattr(item, "page_content", "")
    if not isinstance(metadata, dict) or provider_failed(metadata):
        return None

    title = metadata.get("title")
    url = metadata.get("url") or ""
    if not isinstance(title, str) or not title.strip() or not isinstance(url, str):
        return None
    year = metadata.get("published") or metadata.get("published_date") or ""
    if isinstance(year, datetime):
        year = year.strftime("%Y-%m-%d")
    return {
        "source": metadata.get("source") or "",
        "title": title,
        "url": url,
        "authors": metadata.get("authors") or [],
        "year": year,
        "abstract": metadata.get("abstract") or content or metadata.get("text") or metadata.get("snippet") or "",
    }


def _url_key(value):
    """Ignore scheme and host case while preserving the resource identifier."""
    url = value.strip()
    try:
        parts = urlsplit(url)
    except ValueError:
        return url
    if parts.scheme not in ("https", "http") or not parts.hostname or parts.username is not None:
        return url
    return (parts.scheme, parts.netloc.lower(), parts.path, parts.query, parts.fragment)


def web_search(
    query: str,
    max_results: int = 5,
    source: str = "duckduckgo",
) -> str:
    """Search selected providers in the original priority order and return a JSON array."""
    if type(max_results) is not int or max_results < 1:
        return "[]"
    selected = [name.strip() for name in source.split(",")] if isinstance(source, str) else source
    if not isinstance(selected, (list, tuple, set, frozenset)):
        return "[]"

    seen = set()
    references = []
    for name, lookup in (("duckduckgo", _duckduckgo_search), ("tavily", _tavily_search)):
        if name not in selected:
            continue
        try:
            entries = _entries(lookup(query, max_results=max_results))
        except Exception:
            # The legacy API returns usable records only, with no error envelope.
            continue
        for entry in entries:
            try:
                ref = _reference(entry)
                if ref is None:
                    continue
                key = (ref["title"].strip().lower(), _url_key(ref["url"]))
                if key in seen:
                    continue
                # One malformed document must not prevent delivery of the others.
                json.dumps(ref, ensure_ascii=False, allow_nan=False).encode("utf-8")
            except (AttributeError, TypeError, ValueError, RecursionError):
                continue
            seen.add(key)
            references.append(ref)
    return json.dumps(references[:max_results], ensure_ascii=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Web search (DuckDuckGo, Tavily)")
    parser.add_argument("--query", type=str, default="protein language model", help="Search query")
    parser.add_argument("--max_results", type=int, default=5, help="Max results")
    parser.add_argument("--source", type=str, default="duckduckgo", help="duckduckgo and/or tavily")
    args = parser.parse_args()
    result = web_search(args.query, max_results=args.max_results, source=args.source)
    print(result)
