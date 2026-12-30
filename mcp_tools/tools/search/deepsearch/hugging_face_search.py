"""Search Hugging Face model and dataset metadata."""

from collections.abc import Mapping
from inspect import signature

from huggingface_hub import HfApi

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


def _entries(method, query, limit):
    # Older Hub clients accept a separate descending-sort flag. Do not retry a
    # failed request to discover the signature.
    options = {"search": query, "limit": limit, "sort": "downloads"}
    if "direction" in signature(method).parameters:
        options["direction"] = -1
    entries = method(**options)
    if isinstance(entries, (str, bytes, Mapping)):
        raise ValueError("Expected an iterable of catalogue entries")
    yield from entries


def _resource(row, query, kind):
    name = row.id
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Missing resource identifier")
    downloads = getattr(row, "downloads", None)
    likes = getattr(row, "likes", None)
    content = f"{kind.title()}: {name}\nDownloads: {downloads}\nLikes: {likes}"
    if kind == "model":
        content += f"\nTask: {getattr(row, 'pipeline_tag', None)}"
    path = "datasets/" if kind == "dataset" else ""
    metadata = {
        "source": "huggingface",
        "title": name,
        "url": f"https://huggingface.co/{path}{name}",
        "query": query,
        "type": kind,
    }
    return BaseDocument(page_content=content, metadata=metadata)


def _catalogues(query, max_results, api_key):
    validate(query, max_results)
    # False requests anonymous access. An empty string sends an invalid
    # Bearer header, while None can pick up a cached operator credential.
    api = HfApi(token=(api_key or "").strip() or False)
    # The existing limit applies separately to each catalogue.
    return [
        read_page(
            "models",
            _entries(api.list_models, query, max_results),
            max_results,
            lambda row: _resource(row, query, "model"),
        ),
        read_page(
            "datasets",
            _entries(api.list_datasets, query, max_results),
            max_results,
            lambda row: _resource(row, query, "dataset"),
        ),
    ]


def _hugging_face_search(query: str, max_results: int = 5, api_key: str = "") -> list[BaseDocument]:
    """Return available documents for combined dataset searches."""
    return legacy_documents(_catalogues, query, max_results, api_key)


def query_hugging_face(query: str, max_results: int = 5, api_key: str = "") -> str:
    """Return a structured result for Hub model and dataset catalogues."""
    return catalogue_query(
        _catalogues,
        query,
        max_results,
        api_key,
        source="huggingface",
        suggestion="Check network connection or valid huggingface keys.",
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Hugging Face Search")
    parser.add_argument("--query", type=str, default="machine learning", help="Search query")
    parser.add_argument("--max_results", type=int, default=2, help="Max results")
    args = parser.parse_args()

    print(f"=== query_hugging_face(query='{args.query}', max_results={args.max_results}) ===")
    res = query_hugging_face(args.query, max_results=args.max_results)
    print(res)
