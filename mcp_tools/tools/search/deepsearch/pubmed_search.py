import json
import sys
import time
from pathlib import Path
from typing import List
from xml.etree import ElementTree as ET

import requests

try:
    from langchain_core.documents import Document as BaseDocument
except ImportError:
    class BaseDocument:
        def __init__(self, page_content, metadata):
            self.page_content = page_content
            self.metadata = metadata

try:
    from .response_utils import element_text as _text
    from .response_utils import error_response, query_success_response
except ImportError:
    _dir = Path(__file__).resolve().parent
    if _dir.name == "deepsearch" and str(_dir.parents[3]) not in sys.path:
        sys.path.insert(0, str(_dir.parents[3]))
    from mcp_tools.tools.search.deepsearch.response_utils import element_text as _text
    from mcp_tools.tools.search.deepsearch.response_utils import error_response, query_success_response

SEARCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
FETCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"


def _pubmed_xml(url, params, root_name):
    response = requests.get(url, params=params, timeout=15)
    response.raise_for_status()
    root = ET.fromstring(response.content)
    if root.tag.rsplit("}", 1)[-1] != root_name:
        raise ValueError("Unexpected PubMed document")
    if root.find(".//{*}ERROR") is not None or _text(root.find("{*}ErrorList")):
        raise ValueError("PubMed returned an error")
    return root


def _pubmed_document(record, limit):
    # Restrict fields to the cited document. Corrections and reference lists
    # can themselves contain identifiers and names.
    citation = record.find("{*}MedlineCitation")
    if citation is None:
        citation = record.find("{*}BookDocument")
    if citation is None:
        citation = record
    article = citation.find("{*}Article")
    if article is None:
        article = citation
    pmid = _text(citation.find("{*}PMID"))
    title = (_text(article.find("{*}ArticleTitle"))
             or _text(article.find("{*}VernacularTitle"))
             or _text(article.find("{*}Book/{*}BookTitle")))
    if not pmid.isascii() or not pmid.isdecimal() or not title:
        return None

    authors = []
    for author in article.findall("{*}AuthorList/{*}Author") or article.findall("{*}Author"):
        family = _text(author.find("{*}LastName"))
        given = _text(author.find("{*}Initials")) or _text(author.find("{*}ForeName"))
        name = _text(author.find("{*}CollectiveName")) or f"{family} {given}".strip()
        if name:
            authors.append(name)

    sections = (article.findall("{*}Abstract/{*}AbstractText")
                or article.findall("{*}AbstractText"))
    abstract = "\n".join(filter(None, map(_text, sections)))
    if limit:
        abstract = abstract[:limit]

    date = article.find(".//{*}PubDate")
    year = _text(date.find("{*}Year")) if date is not None else ""
    if year and len(year) == 4 and year.isascii() and year.isdecimal():
        # Preserve the historical normalized year for clients that sort on it.
        published = year + "-01-01"
    elif date is not None:
        published = year or _text(date.find("{*}MedlineDate"))
    else:
        published = ""

    return pmid, BaseDocument(
        page_content=abstract,
        metadata={
            "source": "pubmed", "title": title,
            "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
            "published": published, "published_date": published,
            "authors": authors, "abstract": abstract,
        },
    )


def _pubmed_search(
    query: str,
    max_results: int = 5,
    max_content_length: int = 10000,
    api_key: str = "",
) -> List[BaseDocument]:
    """Legacy list API used by multi-source aggregators."""
    try:
        return _lookup_pubmed(query, max_results, max_content_length)
    except Exception:
        return []


def _lookup_pubmed(
    query: str,
    max_results: int = 5,
    max_content_length: int = 10000,
) -> List[BaseDocument]:
    """Fetch PubMed records. A valid search with no matches returns an empty list."""
    if max_results < 1 or max_content_length < 0:
        raise ValueError("Invalid search limits")
    index = _pubmed_xml(SEARCH_URL, {
        "db": "pubmed", "term": query, "retmax": max_results, "retmode": "xml",
    }, "eSearchResult")
    ids = list(dict.fromkeys(_text(node) for node in index.findall("{*}IdList/{*}Id")))
    count = _text(index.find("{*}Count"))
    if count and (not count.isdecimal() or int(count) < len(ids)):
        raise ValueError("Inconsistent PubMed result count")
    if not ids:
        if count == "0" or (not count and index.find("{*}IdList") is not None):
            return []
        raise ValueError("Missing PubMed identifier list")
    if not all(item.isascii() and item.isdecimal() for item in ids):
        raise ValueError("Invalid PubMed identifier list")

    ids = ids[:max_results]
    root = _pubmed_xml(FETCH_URL, {
        "db": "pubmed", "id": ",".join(ids), "retmode": "xml",
    }, "PubmedArticleSet")
    by_id = {}
    requested = set(ids)
    for record in root:
        if record.tag.rsplit("}", 1)[-1] not in {"PubmedArticle", "PubmedBookArticle"}:
            continue
        parsed = _pubmed_document(record, max_content_length)
        if parsed is not None:
            pmid, document = parsed
            if pmid in requested:
                by_id.setdefault(pmid, document)

    # A batch can return a subset or a different order. Cite only requested records.
    papers = [by_id[pmid] for pmid in ids if pmid in by_id]
    if not papers:
        raise ValueError("No usable records for the returned PubMed identifiers")
    return papers


def query_pubmed(query: str, max_results: int = 5, max_content_length: int = 10000) -> str:
    """
    Execute PubMed search query.
    Returns rich JSON: status, content, execution_context.
    """
    t0 = time.perf_counter()
    try:
        docs = _lookup_pubmed(query, max_results, max_content_length)
        results = [doc.metadata if hasattr(doc, 'metadata') else doc for doc in docs]
        payload = {"query": query, "count": len(results), "results": results}
        content = json.dumps(payload, ensure_ascii=False, default=str)
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        return query_success_response(content, query_time_ms=elapsed_ms, source="pubmed")
    except Exception:
        return error_response(
            "QueryError", "The PubMed search could not be completed.",
            suggestion="Check the search parameters or PubMed API status.",
        )


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="PubMed Search")
    parser.add_argument("--query", type=str, default="BRCA1", help="Search query")
    parser.add_argument("--max_results", type=int, default=2, help="Max results")
    args = parser.parse_args()

    print(f"=== query_pubmed(query='{args.query}', max_results={args.max_results}) ===")
    res = query_pubmed(args.query, max_results=args.max_results)
    print(res)
