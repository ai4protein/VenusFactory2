"""Search GitHub repository metadata."""

from urllib.parse import urlsplit

import requests

if __package__:
    from ._catalogue import BaseDocument, catalogue_query, legacy_documents, read_page, validate
else:
    import sys
    from pathlib import Path

    root = str(Path(__file__).resolve().parents[4])
    if root not in sys.path:
        sys.path.insert(0, root)
    from mcp_tools.tools.search.deepsearch._catalogue import (
        BaseDocument,
        catalogue_query,
        legacy_documents,
        read_page,
        validate,
    )

from mcp_tools.tools.search.provider_status import provider_failed


def _repository(item, query):
    if not isinstance(item, dict) or provider_failed(item):
        raise ValueError("Incomplete repository record")
    title = item.get("full_name")
    url = item.get("html_url")
    if not isinstance(title, str) or not title.strip() or not isinstance(url, str):
        raise ValueError("Missing repository identity")
    link = urlsplit(url)
    if link.scheme != "https" or not link.hostname or link.username or link.password:
        raise ValueError("Invalid repository link")

    description = item.get("description") or "No description provided."
    content = (
        f"Repository: {title}\n"
        f"Description: {description}\n"
        f"Language: {item.get('language')}\n"
        f"Stars: {item.get('stargazers_count')}\n"
        f"Forks: {item.get('forks_count')}\n"
        f"Updated: {item.get('updated_at')}"
    )
    license_info = item.get("license")
    metadata = {
        "source": "github",
        "title": title,
        "url": url,
        "query": query,
        "stars": item.get("stargazers_count"),
        "language": item.get("language"),
        "license": license_info.get("name") if isinstance(license_info, dict) else None,
        "topics": item.get("topics", []),
    }
    return BaseDocument(page_content=content, metadata=metadata)


def _repositories(query, max_results, api_key):
    validate(query, max_results)
    headers = {"Accept": "application/vnd.github.v3+json"}
    if api_key:
        headers["Authorization"] = f"token {api_key}"
    response = requests.get(
        "https://api.github.com/search/repositories",
        headers=headers,
        params={"q": query, "sort": "stars", "order": "desc", "per_page": max_results},
        timeout=25,
    )
    response.raise_for_status()
    data = response.json()
    if (
        response.status_code != 200
        or not isinstance(data, dict)
        or data.get("status", 200) not in (200, "200", "success", "ok")
        or provider_failed(data)
        or data.get("message")
    ):
        raise ValueError("Invalid GitHub response")
    items = data.get("items")
    incomplete = data.get("incomplete_results", False)
    if not isinstance(items, list) or type(incomplete) is not bool:
        raise ValueError("Invalid repository page")
    # We fetch the first page only. A positive total cannot confirm an empty page.
    total = data.get("total_count", len(items))
    if type(total) is not int or total < len(items) or (total and not items):
        raise ValueError("Inconsistent repository count")
    return [read_page("github", items, max_results, lambda item: _repository(item, query), incomplete=incomplete)]


def _github_search(query: str, max_results: int = 5, api_key: str = "") -> list[BaseDocument]:
    """Return repository documents for combined dataset searches."""
    return legacy_documents(_repositories, query, max_results, api_key)


def query_github(query: str, max_results: int = 5, api_key: str = "") -> str:
    """Return a structured result for a GitHub repository search."""
    return catalogue_query(
        _repositories,
        query,
        max_results,
        api_key,
        source="github",
        suggestion="Check network connection or GitHub API keys.",
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="GitHub Search")
    parser.add_argument("--query", type=str, default="machine learning", help="Search query")
    parser.add_argument("--max_results", type=int, default=3, help="Max results")
    args = parser.parse_args()

    print(f"=== query_github(query='{args.query}', max_results={args.max_results}) ===")
    res = query_github(args.query, max_results=args.max_results)
    print(res)
