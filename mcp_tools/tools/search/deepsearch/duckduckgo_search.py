"""Structured DuckDuckGo receipts and the legacy JSON document list."""

import concurrent.futures
import json
import sys
import time
import urllib.parse
from pathlib import Path

import requests
from bs4 import BeautifulSoup

if __package__:
    from .response_utils import error_response, query_success_response
else:
    _dir = Path(__file__).resolve().parent
    if _dir.name == "deepsearch" and str(_dir.parents[3]) not in sys.path:
        sys.path.insert(0, str(_dir.parents[3]))
    from mcp_tools.tools.search.deepsearch.response_utils import error_response, query_success_response


def _html(response):
    if response.status_code != 200:
        raise ValueError("Search request failed")
    text = response.text
    if not isinstance(text, str) or "<" not in text:
        raise ValueError("Invalid HTML response")
    return BeautifulSoup(text, "html.parser")


def _metadata(result, query):
    title_el = result.select_one("h2.result__title")
    link_el = result.select_one("a.result__a")
    desc_el = result.select_one("a.result__snippet")
    title = title_el.get_text().strip() if title_el else ""
    url = link_el.get("href") if link_el else None
    if not title or not isinstance(url, str):
        return None
    if "//duckduckgo.com/l/?" in url:
        url = urllib.parse.parse_qs(urllib.parse.urlparse(url).query).get("uddg", [""])[0]
    if not url.startswith(("http://", "https://")):
        return None
    target = urllib.parse.urlsplit(url)
    if not target.hostname or target.username or target.password:
        return None
    return {
        "title": title,
        "url": url,
        "source": "duckduckgo",
        "query": query,
        "description": desc_el.get_text().strip() if desc_el else "",
    }


def _page_content(item, headers):
    soup = _html(requests.get(item["url"], headers=headers, timeout=5))
    for script in soup(["script", "style", "nav", "footer", "header", "iframe", "noscript"]):
        script.extract()
    parts = []
    count = 0
    for p in soup.find_all(["p", "h1", "h2", "h3"]):
        text = p.get_text().strip()
        if len(text) > 30:
            parts.append(text)
            count += len(text)
        if count >= 1000:
            break
    return "\n".join(parts)


def _lookup(query, max_results):
    if not isinstance(query, str) or not query.strip() or type(max_results) is not int or max_results <= 0:
        raise ValueError("Expected a search term and a positive result limit")

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36"
    }
    search_url = f"https://duckduckgo.com/html/?q={urllib.parse.quote(query)}"
    soup = _html(requests.get(search_url, headers=headers, timeout=10))
    blocks = soup.select("div.result")
    message = soup.select_one(".no-results__message, .result--no-result")
    empty_marker = bool(message and message.get_text(strip=True))
    if (
        empty_marker
        and not soup.select_one("a.result__a")
        and all(block is message or block.select_one(".no-results__message") for block in blocks)
    ):
        return [], False

    items = []
    partial = empty_marker
    for block in blocks[:max_results]:
        try:
            item = _metadata(block, query)
        except ValueError:
            item = None
        if item is None:
            partial = True
        else:
            items.append(item)
    if not items:
        raise ValueError("No recognized search result or explicit empty response")

    # The search hit remains usable when its optional page cannot be retrieved.
    documents = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        jobs = {executor.submit(_page_content, item, headers): item for item in items}
        for future in concurrent.futures.as_completed(jobs):
            item = jobs[future]
            try:
                content = future.result()
            except Exception:
                content = ""
            if not content:
                partial = True
            documents.append({"page_content": content or item["description"], "metadata": item})
    return documents, partial


def _duckduckgo_search(query: str, max_results: int = 5, api_key: str = "") -> str:
    """Return a JSON document array for the combined web search."""
    try:
        documents, _ = _lookup(query, max_results)
        return json.dumps(documents, ensure_ascii=False)
    except Exception:
        return "[]"


def query_duckduckgo(query: str, max_results: int = 5) -> str:
    """Distinguish confirmed empty searches from failures in the structured API."""
    started = time.perf_counter()
    try:
        documents, partial = _lookup(query, max_results)
        for doc in documents:
            doc["metadata"]["snippet"] = doc["metadata"]["description"]
        payload = {"query": query, "count": len(documents), "results": documents}
        if partial:
            payload["status"] = "partial"
        content = json.dumps(payload, ensure_ascii=False)
        elapsed = int((time.perf_counter() - started) * 1000)
        return query_success_response(content, query_time_ms=elapsed, source="duckduckgo")
    except Exception:
        # Exceptions can contain the original search URL and private query text.
        return error_response("QueryError", "DuckDuckGo search incomplete.", suggestion="Check network connection.")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="DuckDuckGo Search")
    parser.add_argument("--query", type=str, default="transformer", help="Search query")
    parser.add_argument("--max_results", type=int, default=2, help="Max results")
    args = parser.parse_args()
    print(query_duckduckgo(args.query, max_results=args.max_results))
