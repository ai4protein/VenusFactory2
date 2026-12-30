import json
import logging
import math
import os
import random
import re
import sys
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any

import requests

try:
    from langchain_core.documents import Document as BaseDocument
except ImportError:
    class BaseDocument:
        def __init__(self, page_content, metadata=None):
            self.page_content = page_content
            self.metadata = metadata or {}

try:
    from .response_utils import error_response, query_success_response
except ImportError:
    _dir = Path(__file__).resolve().parent
    if _dir.name == "deepsearch" and str(_dir.parents[3]) not in sys.path:
        sys.path.insert(0, str(_dir.parents[3]))
    from mcp_tools.tools.search.deepsearch.response_utils import error_response, query_success_response

from mcp_tools.tools.search.provider_status import provider_failed

logger = logging.getLogger(__name__)

_MAX_RETRY_WAIT = 5


class _RateLimited(RuntimeError):
    """The provider refused this request. The search has no result count."""


def _retry_delay(response) -> int | None:
    """Respect delay-seconds and HTTP-date without sleeping longer than the job allows."""
    raw = (getattr(response, "headers", None) or {}).get("Retry-After")
    if not isinstance(raw, str):
        return 1
    raw = raw.strip()
    if raw.isascii() and raw.isdigit():
        digits = raw.lstrip("0") or "0"
        # Reject arbitrarily large integers before conversion.
        if len(digits) > len(str(_MAX_RETRY_WAIT)):
            return None
        return max(1, int(digits))
    if len(raw) <= 64:
        try:
            when = parsedate_to_datetime(raw)
            if when.tzinfo is None:
                when = when.replace(tzinfo=timezone.utc)
            return max(1, math.ceil((when - datetime.now(timezone.utc)).total_seconds()))
        except (ValueError, TypeError, OverflowError):
            pass
    return 1


class SemanticScholarAPIWrapper:
    """Wrapper for Semantic Scholar API."""

    SEMANTIC_SEARCH_URL = "https://api.semanticscholar.org/graph/v1/paper/search"
    SEMANTIC_BASE_URL = "https://api.semanticscholar.org/graph/v1"
    BROWSERS = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36",
    ]

    def __init__(self):
        self._setup_session()

    def _setup_session(self):
        """Initialize session with random user agent"""
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": random.choice(self.BROWSERS),
                "Accept": "text/html,application/xhtml+xml",
                "Accept-Language": "en-US,en;q=0.9",
            }
        )

    def _parse_date(self, date_str: str) -> str | None:
        """Parse date from Semantic Scholar format and return string."""
        if not date_str:
            return None
        try:
            # Check if it's already in YYYY-MM-DD
            datetime.strptime(date_str.strip(), "%Y-%m-%d")
            return date_str.strip()
        except ValueError:
            return None

    def _extract_url_from_disclaimer(self, disclaimer: str) -> str:
        """Extract URL from disclaimer text"""
        url_patterns = [
            r'https?://[^\s,)]+',  # Basic HTTP/HTTPS URL
            r'https?://arxiv\.org/abs/[^\s,)]+',  # arXiv link
            r'https?://[^\s,)]*\.pdf',  # PDF link
        ]

        all_urls = []
        for pattern in url_patterns:
            matches = re.findall(pattern, disclaimer)
            all_urls.extend(matches)

        if not all_urls:
            return ""

        doi_urls = [url for url in all_urls if 'doi.org' in url]
        if doi_urls:
            return doi_urls[0]

        non_unpaywall_urls = [url for url in all_urls if 'unpaywall.org' not in url]
        if non_unpaywall_urls:
            url = non_unpaywall_urls[0]
            if 'arxiv.org/abs/' in url:
                return url.replace('/abs/', '/pdf/')
            return url

        if all_urls:
            url = all_urls[0]
            if 'arxiv.org/abs/' in url:
                return url.replace('/abs/', '/pdf/')
            return url

        return ""

    def get_api_key(self) -> str | None:
        """Get the Semantic Scholar API key from environment variables."""
        api_key = os.getenv("SEMANTIC_SCHOLAR_API_KEY")
        if not api_key or api_key.strip() == "":
            logger.warning("No SEMANTIC_SCHOLAR_API_KEY set or it's empty. Using unauthenticated access with lower rate limits.")
            return None
        return api_key.strip()

    def request_api(self, path: str, params: dict) -> Any:
        """Make a request to the Semantic Scholar API."""
        api_key = self.get_api_key()
        headers = {"x-api-key": api_key} if api_key else {}
        url = f"{self.SEMANTIC_BASE_URL}/{path}"
        for attempt in range(2):
            try:
                response = self.session.get(url, params=params, headers=headers, timeout=15)
                if response.status_code != 429:
                    response.raise_for_status()
                    return response.json() if 200 <= response.status_code < 300 else None
            except requests.exceptions.RequestException as exc:
                response = getattr(exc, "response", None)
                if getattr(response, "status_code", None) != 429:
                    logger.warning("Semantic Scholar request failed.")
                    return None

            delay = _retry_delay(response)
            if attempt or delay is None or delay > _MAX_RETRY_WAIT:
                raise _RateLimited()
            time.sleep(delay)

    def search(self, query: str, max_results: int = 5) -> list[dict[str, Any]]:
        """Keep the list-returning interface for legacy aggregators."""
        try:
            return self._search_checked(query, max_results)
        except Exception:
            return []

    def _search_checked(self, query: str, max_results: int) -> list[dict[str, Any]]:
        """Only an explicit, consistent empty page establishes a zero-result search."""
        if type(max_results) is not int or max_results < 1:
            raise ValueError("Invalid search limit")
        fields = ["title", "abstract", "year", "citationCount", "authors", "url",
                  "publicationDate", "openAccessPdf", "externalIds", "fieldsOfStudy"]
        data = self.request_api("paper/search", {
            "query": query, "limit": max_results, "fields": ",".join(fields),
        })
        if (not isinstance(data, dict) or not isinstance(data.get("data"), list)
                or provider_failed(data) or data.get("message")
                or data.get("status", "ok") not in ("ok", "success")):
            raise ValueError("Invalid Semantic Scholar response")
        rows = data["data"]
        if "total" in data:
            total = data["total"]
            if isinstance(total, str) and total.isascii() and total.isdecimal() and len(total) <= 20:
                total = int(total)
            if type(total) is not int or total < len(rows) or (total and not rows):
                raise ValueError("Inconsistent Semantic Scholar result count")

        results = []
        for item in rows:
            if (not isinstance(item, dict) or provider_failed(item)
                    or item.get("status", "ok") not in ("ok", "success")):
                continue
            title = _text(item.get("title"))
            if not title:
                continue
            pdf = item.get("openAccessPdf")
            pdf = pdf if isinstance(pdf, dict) else {}
            pdf_url = _text(pdf.get("url"))
            if not pdf_url and _text(pdf.get("disclaimer")):
                pdf_url = self._extract_url_from_disclaimer(pdf["disclaimer"])
            authors = item.get("authors")
            authors = authors if isinstance(authors, list) else []
            ids = item.get("externalIds")
            ids = ids if isinstance(ids, dict) else {}
            pmid = ids.get("PubMed", ids.get("PMID"))
            pmid = str(pmid).strip() if type(pmid) in (str, int) else ""
            if not pmid.isascii() or not pmid.isdecimal() or not pmid.lstrip("0"):
                pmid = ""
            results.append({
                "title": title, "abstract": _text(item.get("abstract")),
                "url": _text(item.get("url")), "pdf_url": pdf_url,
                "published_date": self._parse_date(_text(item.get("publicationDate"))),
                "authors": [author["name"].strip() for author in authors
                            if isinstance(author, dict) and _text(author.get("name"))],
                "doi": _text(ids.get("DOI")), "pmid": pmid,
                "citation_count": item.get("citationCount", 0), "categories": item.get("fieldsOfStudy", []),
            })
            if len(results) == max_results:
                break
        if rows and not results:
            raise ValueError("No usable Semantic Scholar records")
        return results


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _lookup_semantic_scholar(query: str, max_results: int) -> list[BaseDocument]:
    results = SemanticScholarAPIWrapper()._search_checked(query, max_results)
    fields = ("title", "url", "published_date", "authors", "abstract", "doi", "pmid")
    return [
        BaseDocument(page_content=row["abstract"], metadata={
            "source": "semantic_scholar", **{key: row[key] for key in fields},
        })
        for row in results
    ]


def _semantic_scholar_search(query: str, max_results: int = 5, max_content_length: int = 10000) -> list[BaseDocument]:
    """Keep the historical list contract for the multi-provider literature search."""
    try:
        return _lookup_semantic_scholar(query, max_results)
    except Exception:
        return []


def query_semantic_scholar(query: str, max_results: int = 5) -> str:
    """Return the normal JSON result envelope or an explicit, sanitized query error."""
    t0 = time.perf_counter()
    try:
        results = [doc.metadata for doc in _lookup_semantic_scholar(query, max_results)]
        payload = {"query": query, "count": len(results), "results": results}
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        return query_success_response(json.dumps(payload, ensure_ascii=False),
                                      query_time_ms=elapsed_ms, source="semantic_scholar")
    except _RateLimited:
        return error_response(
            "QueryError", "Semantic Scholar is temporarily rate limited.",
            suggestion="Retry later or choose another literature source.", code="rate_limited",
        )
    except Exception:
        return error_response(
            "QueryError", "The Semantic Scholar search could not be completed.",
            suggestion="Check the search parameters or Semantic Scholar API availability.",
        )


if __name__ == "__main__":
    import argparse
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description="Semantic Scholar Search")
    parser.add_argument("--query", type=str, default="transformers", help="Search query")
    parser.add_argument("--max_results", type=int, default=2, help="Max results")
    args = parser.parse_args()

    print(f"=== query_semantic_scholar(query='{args.query}', max_results={args.max_results}) ===")
    res = query_semantic_scholar(args.query, max_results=args.max_results)
    print(res)
