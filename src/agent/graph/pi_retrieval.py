"""Literature, database and web retrieval for principal-investigator reports."""
from __future__ import annotations

import concurrent.futures as futures
import json
import re
from contextvars import copy_context

from langchain_core.messages import HumanMessage

from agent.graph.search_results import _extract_deepsearch_data as _extract_deepsearch_data
from agent.graph.search_results import confirmed_empty, search_outcome
from agent.graph.section_evidence import components, reference_keys
from config import get_config
from logger import get_logger
from mcp_tools.common.citations import (
    _format_dataset_citations,
    _format_literature_citations,
    _format_literature_for_reading,
    _format_web_citations,
    _format_web_for_reading,
)

_logger = get_logger("agent.utils")
SEARCH_MAX_RESULTS = get_config().agent.search_max_results
PI_SEARCH_TOOL_NAMES = [
    "query_pubmed", "query_semantic_scholar", "query_arxiv",
    "query_web", "query_serpapi", "query_tavily", "query_duckduckgo",
    "query_github", "query_hugging_face"
]


def _fetch_literature_for_pi(user_text: str, max_results: int = None) -> tuple:
    """Run literature_search tool. Returns (formatted_str_for_prompt, tool_input_dict, raw_output_str) for logging."""
    if max_results is None:
        max_results = SEARCH_MAX_RESULTS
    empty = ("", {}, "")
    try:
        from mcp_tools.tools.tools_agent_hub import get_tools
        tools = get_tools()
        lit_tool = next((t for t in tools if getattr(t, "name", "") == "query_literature_by_keywords"), None)
        if not lit_tool:
            return empty

        query = (user_text or "").strip()[:120]

        if not query:
            return empty
        tool_input = {"query": query, "max_results": max_results, "source": "pubmed"}
        out = lit_tool.invoke(tool_input)
        raw_out = out if isinstance(out, str) else json.dumps(out, ensure_ascii=False)

        if isinstance(out, str):
            data = json.loads(out) if out.strip().startswith("{") else {}
        else:
            data = out if isinstance(out, dict) else {}

        if not data.get("success"):
            return ("", tool_input, raw_out)
        refs_raw = data.get("references", [])

        if isinstance(refs_raw, str):
            try:
                refs = json.loads(refs_raw)
            except json.JSONDecodeError:
                refs = []
        else:
            refs = refs_raw if isinstance(refs_raw, list) else []

        lines = []
        for i, r in enumerate(refs[:5], 1):
            if not isinstance(r, dict):
                continue

            title = r.get("title") or r.get("citation") or "No title"
            authors = r.get("authors") or r.get("author") or ""
            if isinstance(authors, list):
                authors = ", ".join(str(a) for a in authors[:5])
            year = r.get("year") or r.get("published") or ""
            url = r.get("url") or r.get("link") or ""
            lines.append(f"[{i}] {title}. {authors}. {year}. {url}")
        return ("\n".join(lines) if lines else "", tool_input, raw_out)

    except Exception:
        _logger.warning("PI literature search failed")
        return empty


def _refine_query_for_search(user_text: str, max_len: int = 80) -> str:
    """Extract short, search-engine-friendly keywords from the user query.

    The previous version naively took the first 3–4 words, which for a
    request like "Search PubMed for recent PETase engineering studies,
    download PDB 5XJH, ..." kept the meta-instruction ("Search PubMed for
    recent") and dropped the real content keywords (PETase, 5XJH,
    ProteinMPNN). Now:

    1. Strip a small set of meta-verbs at the start ("search", "find",
       "look up", "query", "download", "fetch", "get") and the
       sources they reference ("PubMed for", "in PubMed", "from PDB",
       etc.).
    2. Keep biological identifiers (UniProt accessions, PDB IDs,
       all-caps gene-like tokens, EC numbers) verbatim.
    3. Drop stop-words and prepositions.
    4. Cap at max_len chars.
    """
    t = (user_text or "").strip()
    if not t:
        return ""

    # 1. Strip meta-instruction prefixes
    META_PREFIX = re.compile(
        r"^(please\s+)?(search|find|look\s*(up|for)|query|download|fetch|get|retrieve|use|"
        r"check|analyze|run|predict|examine|investigate)\s+(in\s+|for\s+|from\s+|the\s+)?"
        r"(pubmed|arxiv|semantic\s*scholar|biorxiv|uniprot|pdb|rcsb|alphafold|interpro|string|hpa|brenda|chembl|kegg|ncbi)"
        r"(\s+for\s+|\s+in\s+|\s+by\s+|\s+from\s+|\s+|\s*,\s*)?",
        re.IGNORECASE,
    )
    cleaned = META_PREFIX.sub("", t)
    # also strip ", download PDB ..." trailing meta clauses
    cleaned = re.sub(r",\s*(and\s+)?(use|download|fetch|run|then|use)\s+\S+\s+\S+", " ", cleaned, flags=re.IGNORECASE)

    # 2. Extract biological identifiers verbatim from the ORIGINAL text
    # so PDB IDs / UniProt accessions / EC numbers can never be lost to
    # the meta-prefix stripping above.
    bio_tokens: list[str] = []
    bio_tokens.extend(re.findall(r"\b([1-9][A-Za-z0-9]{3})\b", t))  # PDB IDs
    bio_tokens.extend(re.findall(r"\b([OPQ][0-9][A-Z0-9]{3}[0-9])\b", t))  # UniProt
    bio_tokens.extend(re.findall(r"\b(\d+\.\d+\.\d+\.\d+)\b", t))  # EC numbers
    # 3. Word-level cleanup
    STOP = {
        "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "by", "with",
        "is", "are", "was", "were", "be", "this", "that", "these", "those",
        "studies", "study", "paper", "papers", "literature", "article", "articles",
        "recent", "latest", "new",
    }
    word_re = re.compile(r"\b[A-Za-z][A-Za-z0-9\-]{1,}\b")
    words = [w for w in word_re.findall(cleaned) if w.lower() not in STOP]
    # Dedup preserving order; prepend bio tokens so they're never dropped
    seen = set()
    out: list[str] = []
    for tok in bio_tokens + words:
        k = tok.upper()
        if k in seen:
            continue
        seen.add(k)
        out.append(tok)
        if sum(len(x) + 1 for x in out) > max_len:
            break
    return " ".join(out)[:max_len]


def _parse_results(raw_str: str) -> list:
    return search_outcome(raw_str).items


def _is_search_result_empty(tool_name: str, data: dict) -> bool:
    """True if the search returned success but no usable results (empty refs/results/datasets)."""
    if not data.get("success"):
        return True
    if tool_name == "query_literature_by_keywords":
        refs = data.get("references") or []
        if isinstance(refs, str):
            try:
                refs = json.loads(refs) if refs.strip().startswith("[") else []
            except Exception:
                refs = []
        return not (isinstance(refs, list) and len(refs) > 0)
    if tool_name == "query_web_by_keywords":
        res = data.get("results") or []
        return not (isinstance(res, list) and len(res) > 0) and not (isinstance(data.get("results"), str) and data.get("results"))
    if tool_name == "query_dataset_by_keywords":
        ds = data.get("datasets") or []
        if isinstance(ds, str):
            try:
                ds = json.loads(ds)
            except json.JSONDecodeError:
                return True
        return not (isinstance(ds, list) and len(ds) > 0)
    return True


def _translate_user_query_to_english(user_text: str, llm) -> str:
    """When user asks in non-English, use LLM to translate intent to 2-5 English search keywords."""
    if not llm or not (user_text or "").strip():
        return ""
    try:
        prompt = (
            "Translate this user question into 2-5 short English search keywords for PubMed/scientific literature. "
            "Output ONLY the keywords, nothing else. No quotes, no explanation."
            "\n\nUser question: " + (user_text or "").strip()[:500]
        )
        resp = llm.invoke([HumanMessage(content=prompt)])
        out = (resp.content if hasattr(resp, "content") else str(resp)).strip()[:120]
        # Ensure output is ASCII-safe (English); if LLM returned non-ASCII, fall through to empty
        if out and not any(ord(c) > 127 for c in out):
            return out
    except Exception:
        pass
    return ""


def _failed_search(kind: str) -> str:
    # Exception text can contain the user's query or provider credentials.
    return json.dumps({"success": False, "status": "error", "error": {"type": kind}})


def _invoke_search(tool, arguments: dict) -> str:
    if tool is None:
        return _failed_search("ToolUnavailable")
    try:
        value = tool.invoke(arguments)
        raw = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        # Preserve malformed code units as JSON escapes in the tool receipt.
        # The decoder checks individual records before they enter a citation.
        return raw.encode("utf-8", errors="backslashreplace").decode("utf-8")
    except PermissionError:
        return _failed_search("PermissionDenied")
    except TimeoutError:
        return _failed_search("Timeout")
    except Exception:
        return _failed_search("QueryError")


def _collect_searches(tools: dict, plan: list) -> tuple[dict, list, bool]:
    """One result per requested source, in plan order, with a shared collection deadline."""
    if not plan:
        return {}, [], False

    pool = futures.ThreadPoolExecutor(max_workers=min(6, len(plan)))
    jobs = {}
    received = {}
    try:
        for name, arguments in plan:
            # Request-scoped restrictions need their own copy in each worker.
            task = pool.submit(copy_context().run, _invoke_search, tools.get(name), arguments)
            jobs[task] = (name, arguments)
        try:
            for task in futures.as_completed(jobs, timeout=120):
                name, _ = jobs[task]
                try:
                    received[name] = task.result()
                except Exception:
                    received[name] = _failed_search("QueryError")
        except futures.TimeoutError:
            # The iterator, not just an individual future, can time out.
            for task, (name, _) in jobs.items():
                if name not in received:
                    task.cancel()
                    received[name] = _failed_search("Timeout")
    finally:
        # Already running calls stop at their provider timeouts. They cannot
        # update the returned evidence or cause a second dispatch.
        pool.shutdown(wait=False, cancel_futures=True)

    found = {}
    logged = []
    empty = True
    for name, arguments in plan:
        raw = received[name]
        result = search_outcome(raw)
        if result.ok and not result.items and not confirmed_empty(raw):
            raw = _failed_search("UnusableResponse")
            result = search_outcome(raw)
        empty = empty and result.ok and not result.items
        found[name] = result.items
        logged.append((name, arguments, raw))
    return found, logged, empty


def _publication_ids(row: dict) -> set:
    """Match explicit bibliographic identifiers across hosts, ignoring placeholder values."""
    ids = set()
    doi = str(row.get("doi") or "").strip().casefold()
    for prefix in ("https://doi.org/", "http://doi.org/", "https://dx.doi.org/", "http://dx.doi.org/", "doi:"):
        if doi.startswith(prefix):
            doi = doi[len(prefix):].strip()
            break
    if re.fullmatch(r"10\.[0-9]+/\S+", doi):
        ids.add(("doi", doi))
    pmid = str(row.get("pmid") or "").strip().lstrip("0")
    if pmid.isascii() and pmid.isdecimal():
        ids.add(("pmid", pmid))
    return ids


def _merge_records(found: dict, names: list, limit: int, displayed_urls: set, *,
                   publications=False, identities=None) -> list:
    """Keep source priority and all aliases of every displayed record."""
    records = []
    groups = []
    for name in names:
        for item in found[name]:
            record = {"title": item} if isinstance(item, str) else item
            link = record.get("url") or record.get("link") or record.get("html_url")
            url = link.strip() if isinstance(link, str) else ""
            if url and url in displayed_urls:
                continue
            ids = _publication_ids(record) if publications else set()
            if ids and not (record.get("title") or record.get("citation") or "").strip():
                kind, value = min(ids)
                record = {**record, "title": f"{kind.upper()} {value}"}
            if url:
                ids.add(("url", url))
                record = {**record, "url": url}
            if not ids:
                ids.add(("record", json.dumps(record, sort_keys=True, ensure_ascii=False)))
            records.append(record)
            groups.append(ids)

    merged = []
    for index, aliases in components(groups):
        if len(merged) >= limit:
            break
        merged.append(records[index])
        displayed_urls.update(value for kind, value in aliases if kind == "url")
        if identities is not None:
            identities.append(reference_keys(aliases))
    return merged


def _run_section_search(
    query: str, max_results: int = None, mode: str = "full", *, identities=None,
) -> tuple:
    """Per-section deep-research: parallel-invoke literature + web sources,
    merge/dedupe, then fall back to structural-DB metadata if empty.

    ``mode``:
      - ``full``: PubMed + S2 + arXiv + bioRxiv + configured web routes
      - ``lite``: PubMed + Semantic Scholar + configured web routes (Expert timeline-friendly)
    """
    if max_results is None:
        max_results = SEARCH_MAX_RESULTS
    query = (query or "").strip()[:80]
    if not query:
        return ([], [])
    try:
        from mcp_tools.tools.tools_agent_hub import get_tools
        tools = get_tools()
        tools_dict = {getattr(t, "name", ""): t for t in tools}
    except Exception:
        return ([], [])

    sections: list = []

    if (mode or "full").strip().lower() == "lite":
        LITERATURE = ["query_pubmed", "query_semantic_scholar"]
        WEB = ["query_web"]
    else:
        LITERATURE = ["query_pubmed", "query_semantic_scholar", "query_arxiv", "query_biorxiv"]
        WEB = ["query_web"]
    plan = [(tn, {"query": query, "max_results": max_results})
            for tn in LITERATURE + WEB]

    results, logged, confirmed_miss = _collect_searches(tools_dict, plan)
    displayed = set()
    deduped_lit = _merge_records(results, LITERATURE, max_results * 2, displayed,
                                  publications=True, identities=identities)
    if deduped_lit:
        lines = _format_literature_for_reading(deduped_lit, max_n=max_results * 2, abstract_max=400)
        if lines:
            sections.extend(lines)

    deduped_web = _merge_records(results, WEB, max_results * 2, displayed, identities=identities)
    if deduped_web:
        lines = _format_web_for_reading(deduped_web, max_n=max_results * 2, snippet_max=300)
        if lines:
            sections.extend(lines)

    if not sections and confirmed_miss:
        try:
            db_sections = _pi_database_fallback(query, tools_dict)
            if db_sections:
                sections.extend(db_sections)
                logged.append(("__db_fallback__",
                              {"query": query, "via": "_pi_database_fallback"},
                              json.dumps({"sections_added": len(db_sections)})))
        except Exception:
            logged.append(("__db_fallback__", {"query": query}, _failed_search("QueryError")))

    if not sections:
        return ([], logged)
    return (sections, logged)


def _pi_database_fallback(query: str, tools_dict: dict) -> list:
    """Last-resort fallback: when literature + web search return nothing,
    parse the query for identifier patterns (PDB IDs, UniProt accessions,
    gene names) and call the corresponding structural / functional database
    endpoints directly. Returns a list of formatted text sections.

    Patterns recognized:
    - 4-character PDB ID: e.g. 5XJH, 1ABC → download_rcsb_entry_metadata_by_pdb_id
    - UniProt accession (1 letter + 5-10 alphanumeric): e.g. P04637, A0A0A0A → download_uniprot_meta_by_id
    - All-caps gene-like token (3-12 chars, ≥1 letter): TP53, EGFR, PETase →
      download_uniprot_search_by_query + download_string_map_ids
    """
    import re as _re

    sections: list = []
    seen_ids = set()

    def _try_tool(tool_name: str, tool_input: dict, label_prefix: str) -> str | None:
        tool = tools_dict.get(tool_name)
        if not tool:
            return None
        try:
            out = tool.invoke(tool_input)
            raw = out if isinstance(out, str) else json.dumps(out, ensure_ascii=False)
            data = json.loads(raw) if isinstance(raw, str) and raw.strip().startswith("{") else {}
            if data.get("status") == "error" or data.get("success") is False:
                return None
            # Pull preview content / metadata so SC sees real data
            preview = (data.get("content_preview")
                       or data.get("biological_metadata")
                       or data.get("data")
                       or data)
            preview_str = (json.dumps(preview, ensure_ascii=False)[:2000]
                           if not isinstance(preview, str) else preview[:2000])
            return f"**{label_prefix}**\n{preview_str}"
        except Exception:
            return None

    # PDB IDs
    for pdb_id in _re.findall(r"\b([1-9][A-Za-z0-9]{3})\b", query):
        if pdb_id.upper() in seen_ids:
            continue
        seen_ids.add(pdb_id.upper())
        s = _try_tool(
            "download_rcsb_entry_metadata_by_pdb_id",
            {"pdb_id": pdb_id.upper(), "out_path": f"/tmp/pi_rcsb_{pdb_id.upper()}.json"},
            f"RCSB metadata for PDB {pdb_id.upper()}",
        )
        if s:
            sections.append(s)

    # UniProt accessions
    for up_id in _re.findall(r"\b([OPQ][0-9][A-Z0-9]{3}[0-9]|[A-NR-Z][0-9]([A-Z][A-Z0-9]{2}[0-9]){1,2})\b", query):
        # Above regex returns tuples for the second alternative; collapse
        if isinstance(up_id, tuple):
            up_id = up_id[0]
        if up_id in seen_ids:
            continue
        seen_ids.add(up_id)
        s = _try_tool(
            "download_uniprot_meta_by_id",
            {"uniprot_id": up_id, "out_path": f"/tmp/pi_uniprot_{up_id}.json"},
            f"UniProt metadata for {up_id}",
        )
        if s:
            sections.append(s)

    # Gene-like all-caps tokens (only try if we have NO sections yet — keeps
    # this cheap; gene-symbol lookups can be slow). Try HPA (per-gene record)
    # first because it's a fast REST endpoint that returns rich
    # functional+expression context in one call. STRING mapping is a cheap
    # backup if HPA doesn't have an entry.
    if not sections:
        STOP_TOKENS = {"PDB", "FASTA", "JSON", "API", "HTTP", "DNA", "RNA",
                       "PETase", "EGFR", "STRING", "UNIPROT", "INTERPRO",
                       "HPA", "KEGG", "MMSEQS", "BLAST", "NCBI", "REST"}
        # Note: PETase / EGFR ARE valid gene names — STOP_TOKENS is just to
        # skip obvious non-gene acronyms. We still try them because the
        # gene-lookup just returns empty for non-genes.
        STOP_TOKENS = {"PDB", "FASTA", "JSON", "API", "HTTP", "DNA", "RNA",
                       "STRING", "UNIPROT", "INTERPRO", "HPA", "KEGG",
                       "MMSEQS", "BLAST", "NCBI", "REST"}
        for tok in _re.findall(r"\b([A-Z][A-Z0-9]{2,11})\b", query):
            if tok in seen_ids or tok in STOP_TOKENS:
                continue
            seen_ids.add(tok)
            s = _try_tool(
                "download_hpa_protein_by_gene",
                {"gene_name": tok,
                 "out_path": f"/tmp/pi_hpa_{tok}.json"},
                f"Human Protein Atlas record for gene {tok}",
            )
            if s:
                sections.append(s)
                break  # one gene is enough for context
            # HPA empty → try STRING id mapping (still gives a hit list with
            # functional annotations)
            s2 = _try_tool(
                "download_string_map_ids",
                {"identifiers": tok,
                 "out_dir": "/tmp",
                 "species": 9606,
                 "limit": 3,
                 "echo_query": True,
                 "filename": f"pi_string_{tok}.tsv"},
                f"STRING ID mapping for gene {tok}",
            )
            if s2:
                sections.append(s2)
                break
    return sections


def _fetch_search_for_pi_report(user_text: str, max_results: int = None, llm=None) -> tuple:
    """Deep-research mode: query ALL configured sources in parallel for each
    of three search groups (literature, web, datasets), merge results across
    sources within each group (deduping by URL/DOI/PMID), then fall back to
    structural-database metadata when everything else is empty.

    Returns (combined_str_with_citations, list of (tool_name, inputs, raw_output)).

    Source coverage (was fallback-chain, now merge):
    - Literature: PubMed + Semantic Scholar + arXiv + bioRxiv (4)
    - Web:        configured web routes (2)
    - Datasets:   GitHub + HuggingFace (2)
    - FDA:        query_fda when query mentions a drug-related keyword (1)
    - DB metadata fallback: RCSB/UniProt/HPA/STRING when bio identifiers
      are present in the prompt
    """
    if max_results is None:
        max_results = SEARCH_MAX_RESULTS

    # Use English keywords: if user_text has non-ASCII, translate via LLM
    has_non_ascii = any(ord(c) > 127 for c in (user_text or ""))
    query = ""
    if has_non_ascii and llm:
        query = _translate_user_query_to_english(user_text, llm)
    if not query:
        query = _refine_query_for_search(user_text, 80) or (user_text or "").strip()[:80]
    if not query:
        return ("", [])

    logged = []
    try:
        from mcp_tools.tools.tools_agent_hub import get_tools
        tools = get_tools()
        tools_dict = {getattr(t, "name", ""): t for t in tools}

        sections: list = []

        # Build the parallel invocation plan
        LITERATURE = ["query_pubmed", "query_semantic_scholar", "query_arxiv", "query_biorxiv"]
        WEB = ["query_web"]
        DATASETS = ["query_github", "query_hugging_face"]

        # FDA only triggered when query looks drug/clinical-related
        FDA_KEYWORDS = ("drug", "compound", "inhibitor", "small molecule", "clinical",
                        "FDA", "approved", "trial", "adverse", "antibody", "biologic")
        plan: list[tuple[str, dict]] = []
        for tn in LITERATURE + WEB + DATASETS:
            plan.append((tn, {"query": query, "max_results": max_results}))
        if any(kw.lower() in user_text.lower() for kw in FDA_KEYWORDS) and "query_fda" in tools_dict:
            plan.append(("query_fda", {"query": query, "max_results": max_results}))

        results, logged, confirmed_miss = _collect_searches(tools_dict, plan)
        displayed = set()
        next_index = 1
        lit_refs = _merge_records(results, LITERATURE, max_results * 2, displayed, publications=True)
        if lit_refs:
            lines = _format_literature_citations(lit_refs, max_n=max_results * 2)
            if lines:
                productive = [t for t in LITERATURE if results[t]]
                source_tag = ", ".join(t.replace("query_", "") for t in productive) or "literature"
                sections.append(f"**Literature ({source_tag})**\n" + "\n".join(lines))
                next_index += len(lines)

        web_refs = _merge_records(results, WEB, max_results * 2, displayed)
        if web_refs:
            lines = _format_web_citations(web_refs, max_n=max_results * 2, start=next_index)
            if lines:
                productive_web = [t for t in WEB if results[t]]
                source_tag = ", ".join(t.replace("query_", "") for t in productive_web) or "web"
                sections.append(f"**Web ({source_tag})**\n" + "\n".join(lines))
                next_index += len(lines)

        ds_refs = _merge_records(results, DATASETS, max_results * 2, displayed)
        if ds_refs:
            lines = _format_dataset_citations(ds_refs, max_n=max_results * 2, start=next_index)
            if lines:
                productive_ds = [t for t in DATASETS if results[t]]
                source_tag = ", ".join(t.replace("query_", "") for t in productive_ds) or "datasets"
                sections.append(f"**Datasets ({source_tag})**\n" + "\n".join(lines))
                next_index += len(lines)

        # FDA (when triggered)
        if "query_fda" in results:
            fda_refs = results["query_fda"]
            if fda_refs:
                fda_lines = []
                for r in fda_refs[:max_results]:
                    if isinstance(r, dict):
                        nm = r.get("title") or r.get("name") or r.get("brand_name") or "FDA record"
                        url = r.get("url") or r.get("link") or ""
                        label = f"[{nm}]({url})" if url else nm
                        fda_lines.append(f"[{next_index}] {label}")
                        next_index += 1
                if fda_lines:
                    sections.append("**FDA (drug/clinical context)**\n" + "\n".join(fda_lines))

        if not sections and confirmed_miss:
            try:
                db_sections = _pi_database_fallback(user_text, tools_dict)
                if db_sections:
                    sections.append(
                        "**Database metadata (cite as [1], [2], ...)**\n"
                        + "\n\n".join(db_sections)
                    )
                    logged.append((
                        "__db_fallback__",
                        {"query": user_text},
                        json.dumps({"sections_added": len(db_sections)}),
                    ))
            except Exception:
                logged.append(("__db_fallback__", {"query": user_text}, _failed_search("QueryError")))
                return ("Search incomplete.", logged)

        if not sections:
            return ("No search results." if confirmed_miss else "Search incomplete.", logged)
        intro = "References from search (use [1], [2], etc. in your report):\n\n"
        if any(not search_outcome(raw).ok for _, _, raw in logged):
            intro = "Search incomplete. Some sources were unavailable.\n\n" + intro
        return (intro + "\n\n".join(sections), logged)
    except Exception:
        _logger.warning("PI report search incomplete")
        return ("Search incomplete.", logged)
