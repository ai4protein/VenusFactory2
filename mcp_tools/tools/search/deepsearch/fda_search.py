from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

try:
    from .fda.fda_query import FDAQuery, _checked_page
except ImportError:
    _dir = Path(__file__).resolve().parent
    if _dir.name == "deepsearch" and str(_dir.parents[3]) not in sys.path:
        sys.path.insert(0, str(_dir.parents[3]))
    from mcp_tools.tools.search.deepsearch.fda.fda_query import FDAQuery, _checked_page

try:
    from .response_utils import error_response, query_success_response
except ImportError:
    _dir = Path(__file__).resolve().parent
    if _dir.name == "deepsearch" and str(_dir.parents[3]) not in sys.path:
        sys.path.insert(0, str(_dir.parents[3]))
    from mcp_tools.tools.search.deepsearch.response_utils import error_response, query_success_response

from mcp_tools.tools.search.provider_status import provider_failed


def _rows(page: dict) -> list:
    if page == {"error": "No results found", "results": []}:
        return []
    checked = _checked_page(page)
    if "error" in checked:
        raise ValueError("Search did not complete")
    return checked["results"]


def _strings(value) -> list[str]:
    if isinstance(value, str):
        value = [value]
    return [s.strip() for s in value if isinstance(s, str) and s.strip()] if isinstance(value, list) else []


def _date(value) -> str:
    if not isinstance(value, str):
        return ""
    if len(value) == 8 and value.isdigit():
        return f"{value[:4]}-{value[4:6]}-{value[6:]}"
    return value


def _short(text: str, limit: int) -> str:
    text = text.replace("\n", " ")
    return text[:limit] + "..." if limit and len(text) > limit else text


def _event(entry, query, limit):
    patient = entry.get("patient")
    if not isinstance(patient, dict):
        return None
    drugs = patient.get("drug") or []
    reactions = patient.get("reaction") or []
    if not isinstance(drugs, list) or not isinstance(reactions, list):
        return None
    names, indications, reactions_seen = [], [], []
    for item in drugs:
        if isinstance(item, dict):
            names.extend(_strings(item.get("medicinalproduct")))
            indications.extend(_strings(item.get("drugindication")))
    for item in reactions:
        if isinstance(item, dict):
            reactions_seen.extend(_strings(item.get("reactionmeddrapt")))
    if not (names or indications or reactions_seen):
        return None
    parts = []
    if indications:
        parts.append("Indication: " + "; ".join(indications[:3]))
    if reactions_seen:
        parts.append("Reactions: " + "; ".join(reactions_seen[:5]))
    date = _date(entry.get("receivedate"))
    return {
        "source": "fda_event",
        "title": names[0] if names else f"Adverse event: {query}",
        "url": "https://open.fda.gov/apis/drug/event/",
        "authors": [],
        "published": date,
        "published_date": date,
        "abstract": _short(" ".join(parts) or "FAERS adverse event report.", limit),
    }


def _label(entry, query, limit):
    record = entry.get("openfda")
    if not isinstance(record, dict):
        return None
    names = _strings(record.get("brand_name")) or _strings(record.get("generic_name"))
    if not names:
        return None
    desc = _strings(entry.get("description")) or _strings(entry.get("indications_and_usage"))
    date = _date(entry.get("effective_time"))
    url = ""
    numbers = _strings(record.get("application_number"))
    if numbers:
        number = numbers[0].replace("ANDA", "").replace("NDA", "").replace("BLA", "")
        if number.isascii() and number.isdigit():
            url = "https://www.accessdata.fda.gov/scripts/cder/daf/index.cfm?event=overview.process&ApplNo=" + number
    return {
        "source": "fda",
        "title": names[0].title(),
        "url": url,
        "authors": _strings(record.get("manufacturer_name")),
        "published": date,
        "published_date": date,
        "abstract": _short(desc[0] if desc else "", limit),
    }


def _items(rows, convert, query, length):
    for row in rows:
        if not isinstance(row, dict) or provider_failed(row):
            continue
        item = convert(row, query, length)
        if item is not None:
            yield item


def _events_to_items(events: list[dict], query: str, max_content_length: int) -> list[dict[str, Any]]:
    return list(_items(events, _event, query, max_content_length))


def _lookup_fda(query: str, max_results: int, max_content_length: int) -> list[dict[str, Any]]:
    if (not isinstance(query, str) or not query.strip()
            or type(max_results) is not int or max_results < 1
            or type(max_content_length) is not int or max_content_length < 0):
        raise ValueError("Invalid search parameters")
    fda = FDAQuery()
    query_clean = query.strip()
    query_upper = query_clean.upper()

    label_searches = [
        f"openfda.generic_name:{query_clean}+OR+openfda.brand_name:{query_clean}",
        f"openfda.generic_name:{query_upper}+OR+openfda.brand_name:{query_upper}",
        f"openfda.generic_name:*{query_clean}*+OR+openfda.brand_name:*{query_clean}*",
        f"purpose:*{query_clean}*",
        f"indications_and_usage:*{query_clean}*",
    ]
    for search_str in dict.fromkeys(label_searches):
        rows = _rows(fda.query("drug", "label", search=search_str, limit=max_results))
        if rows:
            out = list(_items(rows, _label, query_clean, max_content_length))
            if not out:
                raise ValueError("No usable records")
            return out[:max_results]

    # Only a confirmed miss permits the existing secondary query.
    rows = _rows(fda.query_drug_events(query_clean, limit=max_results))
    out = _events_to_items(rows, query_clean, max_content_length)
    if rows and not out:
        raise ValueError("No usable records")
    return out[:max_results]


def _fda_search(
    query: str, max_results: int = 5, max_content_length: int = 10000,
) -> list[dict[str, Any]]:
    """Retain the list interface for callers that combine multiple providers."""
    try:
        return _lookup_fda(query, max_results, max_content_length)
    except Exception:
        return []


def query_fda(query: str, max_results: int = 5, max_content_length: int = 10000) -> str:
    """
    Search FDA drug labeling database.
    Returns rich JSON: status, content, execution_context.
    """
    t0 = time.perf_counter()
    try:
        results = _lookup_fda(query, max_results, max_content_length)
        payload = {"query": query, "count": len(results), "results": results}
        content = json.dumps(payload, ensure_ascii=False, default=str)
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        return query_success_response(content, query_time_ms=elapsed_ms, source="fda")
    except Exception:
        return error_response("QueryError", "The search could not be completed.",
                              suggestion="Check network connection or FDA API key.")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="FDA Drug Label Search")
    parser.add_argument("--query", type=str, default="aspirin", help="Drug name query")
    parser.add_argument("--max_results", type=int, default=5, help="Max results")
    args = parser.parse_args()

    print(f"=== query_fda(query='{args.query}', max_results={args.max_results}) ===")
    res = query_fda(args.query, max_results=args.max_results)
    print(res)
