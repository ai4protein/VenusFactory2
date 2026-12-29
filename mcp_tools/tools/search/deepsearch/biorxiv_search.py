import json
import re
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import requests

try:
    from langchain_core.documents import Document as BaseDocument
except ImportError:
    class BaseDocument:
        def __init__(self, page_content, metadata):
            self.page_content = page_content
            self.metadata = metadata

try:
    from .response_utils import error_response, query_success_response
except ImportError:
    _dir = Path(__file__).resolve().parent
    if _dir.name == "deepsearch" and str(_dir.parents[3]) not in sys.path:
        sys.path.insert(0, str(_dir.parents[3]))
    from mcp_tools.tools.search.deepsearch.response_utils import error_response, query_success_response


from mcp_tools.tools.search.provider_status import provider_failed

BASE_URL = "https://api.biorxiv.org/details/biorxiv"


def _accepted(data):
    return (
        isinstance(data, dict)
        and not provider_failed(data)
        and str(data.get("status", "ok")).strip().lower() in ("ok", "success")
    )


def _collection(data, max_results):
    """An empty list is a miss only when the provider reported no errors."""
    if not _accepted(data) or not isinstance(data.get("collection"), list):
        raise ValueError("Invalid bioRxiv response")
    rows = data["collection"]
    messages = data.get("messages", [])
    if not isinstance(messages, list) or not all(map(_accepted, messages)):
        raise ValueError("bioRxiv reported an error")
    counts = []
    for message in [data, *messages]:
        for key in ("count", "total"):
            if key in message:
                value = str(message[key]).strip()
                if not value.isascii() or not value.isdecimal():
                    raise ValueError("Invalid bioRxiv result count")
                counts.append(int(value))

    by_doi = {}
    for item in rows:
        doc = _preprint(item)
        if doc is not None:
            by_doi.setdefault(doc.metadata["doi"].casefold(), doc)
            if len(by_doi) >= max_results:
                break
    if rows and not by_doi:
        raise ValueError("No usable records in bioRxiv collection")
    if any(count < len(by_doi) or (count and not rows) for count in counts):
        raise ValueError("Inconsistent bioRxiv result count")
    return list(by_doi.values())


def _preprint(item):
    if not _accepted(item):
        return None
    required = ("title", "date", "authors", "abstract", "doi")
    if any(not isinstance(item.get(key), str) for key in required):
        return None
    title = item["title"].strip()
    doi = item["doi"].strip()
    version = str(item.get("version", "1")).strip()
    if not title or not re.fullmatch(r"10\.[0-9]+/[^\s?#]+", doi) or not re.fullmatch(r"[1-9][0-9]*", version):
        return None
    try:
        date = datetime.strptime(item["date"], "%Y-%m-%d")
    except ValueError:
        return None
    metadata = {
        "source": "biorxiv",
        "title": title,
        "doi": doi,
        "url": f"https://www.biorxiv.org/content/{doi}v{version}",
        "published_date": date,
        "authors": item["authors"].split("; "),
        "abstract": item["abstract"],
    }
    pmid = str(item.get("pmid", "")).strip()
    if pmid.isascii() and pmid.isdecimal() and pmid.strip("0"):
        metadata["pmid"] = pmid
    return BaseDocument(page_content=item["abstract"], metadata=metadata)


def _lookup_biorxiv(query, max_results, days):
    """Query the original first page, keeping the first usable version of each DOI."""
    if max_results < 1 or days < 1:
        raise ValueError("Invalid search limits")
    end = datetime.now()
    start = end - timedelta(days=days)
    url = f"{BASE_URL}/{start:%Y-%m-%d}/{end:%Y-%m-%d}/0"
    category = query.lower().replace(" ", "_")
    params = {"category": category} if category else {}
    for attempt in range(3):
        try:
            response = requests.get(url, params=params, timeout=15)
            response.raise_for_status()
            break
        except requests.RequestException as exc:
            if attempt == 2 or (exc.response is not None and exc.response.status_code < 500):
                raise

    return _collection(response.json(), max_results)


def _biorxiv_search(query: str, max_results: int = 5, days: int = 30) -> list[BaseDocument]:
    """Legacy list API used by multi-source aggregators."""
    try:
        return _lookup_biorxiv(query, max_results, days)
    except Exception:
        return []


def query_biorxiv(query: str, max_results: int = 5, days: int = 30) -> str:
    """Search by category. Only a completed search may report an empty collection."""
    t0 = time.perf_counter()
    try:
        docs = _lookup_biorxiv(query, max_results, days)
        results = [doc.metadata for doc in docs]
        payload = {"query": query, "count": len(results), "results": results}
        content = json.dumps(payload, ensure_ascii=False, default=str)
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        return query_success_response(content, query_time_ms=elapsed_ms, source="biorxiv")
    except Exception:
        return error_response(
            "QueryError", "The bioRxiv search could not be completed.",
            suggestion="Check the search parameters or bioRxiv API status.",
        )


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="bioRxiv literature search")
    parser.add_argument("--query", type=str, default="bioinformatics", help="Search query (category)")
    parser.add_argument("--max_results", type=int, default=5, help="Max results")
    args = parser.parse_args()

    print(f"=== query_biorxiv(query='{args.query}', max_results={args.max_results}) ===")
    res = query_biorxiv(args.query, max_results=args.max_results)
    print(res)
