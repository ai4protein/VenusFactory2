"""Shared receipt handling for public repository and catalogue metadata."""

import json
import time
from dataclasses import dataclass, field
from itertools import islice

from .response_utils import error_response, query_success_response

try:
    from langchain_core.documents import Document as BaseDocument
except ImportError:

    @dataclass
    class BaseDocument:
        page_content: str
        metadata: dict


def validate(query: str, max_results: int) -> None:
    if not isinstance(query, str) or not query.strip() or type(max_results) is not int or max_results <= 0:
        raise ValueError("Expected a search term and a positive result limit")


@dataclass
class CataloguePage:
    provider: str
    documents: list[BaseDocument] = field(default_factory=list)
    incomplete: bool = False

    def attempt(self) -> dict:
        status = "completed" if self.documents else "empty"
        return {"provider": self.provider, "status": "unavailable" if self.incomplete else status}


def read_page(provider, rows, limit, convert, *, incomplete=False) -> CataloguePage:
    """Preserve good records if another row or a later page fails."""
    page = CataloguePage(provider, incomplete=incomplete)
    try:
        for row in islice(rows, limit):
            try:
                document = convert(row)
            except (AttributeError, TypeError, ValueError):
                page.incomplete = True
                continue
            page.documents.append(document)
    except Exception:
        # Some clients do not send the request until the first iteration.
        page.incomplete = True
    return page


def legacy_documents(fetch, query, max_results, api_key) -> list[BaseDocument]:
    """The combined dataset search consumes documents and skips failed sources."""
    try:
        return [doc for page in fetch(query, max_results, api_key) for doc in page.documents]
    except Exception:
        return []


def catalogue_query(fetch, query, max_results, api_key, *, source, suggestion) -> str:
    started = time.perf_counter()
    try:
        pages = fetch(query, max_results, api_key)
        results = [doc.metadata for page in pages for doc in page.documents]
        data = {"query": query, "count": len(results), "results": results}
        if any(page.incomplete for page in pages):
            if not results:
                raise ValueError("Incomplete catalogue search")
            data["attempts"] = [page.attempt() for page in pages]
        content = json.dumps(data, ensure_ascii=False)
        elapsed = int((time.perf_counter() - started) * 1000)
        return query_success_response(content, query_time_ms=elapsed, source=source)
    except Exception:
        # Provider exceptions may include the full request or the access token.
        return error_response("QueryError", f"Could not complete the {source} search.", suggestion=suggestion)
