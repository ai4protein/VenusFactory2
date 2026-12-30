# Retrieval adapters

Start with the entry point that callers use. A registration gives an operation a name and a schema. Runtime configuration, capability policy and queue limits then determine availability.

| Area | Entry points | Shared code |
| --- | --- | --- |
| Database | [Agent](../../mcp_tools/tools/database/tools_agent.py), [HTTP](../../mcp_tools/tools/database/tools_api.py), [MCP](../../mcp_tools/tools/database/tools_mcp.py) | [Responses](../../mcp_tools/tools/database/_responses.py), [bibliographic files](../../mcp_tools/tools/database/_literature.py), [identifier lists](../../mcp_tools/tools/database/_identifiers.py) |
| Search | [Agent](../../mcp_tools/tools/search/tools_agent.py), [HTTP](../../mcp_tools/tools/search/tools_api.py), [MCP](../../mcp_tools/tools/search/tools_mcp.py) | [Web transport](../../mcp_tools/tools/search/web_provider.py) and [search results](../../mcp_tools/tools/search/deepsearch/response_utils.py) |
| Research | [Agent](../../mcp_tools/tools/research/tools_agent.py), [MCP](../../mcp_tools/tools/research/tools_mcp.py) | [Service dispatch](../../mcp_tools/tools/research/services.py) and [knowledge queries](../../mcp_tools/tools/research/knowledge_queries.py) |

## Keep the public contract stable

- Match the underlying operation before comparing names. Some MCP names are aliases. The five HPA database bindings are specific to the Agent layer. The Research layer uses both decorators and factories. The web app exposes reports in [its own router](../../backend/web_v2/report_api.py).
- Register the guarded handler with FastAPI. Put the route decorator above `guard_operation` and use the operation name checked by [capability policy](../../mcp_tools/tools/capability_policy.py). A denied operation must stop before provider dispatch.
- Keep provider-specific request construction, timeouts, status handling and path sanitization with the provider. Reuse serializers only for compatible result shapes. Keep the provider's serializer for values that need a custom JSON conversion.
- HTTP and MCP use `split_identifiers`. A multi-value input yields the stripped nonempty parts. A single part yields that part. If there are no parts the original trimmed input is returned. The Agent layer retains its historical single-value behavior. For example, `item,` remains `item,` in the Agent layer and becomes `item` in HTTP and MCP.

## Response shapes

| Result | Contract |
| --- | --- |
| Error | The JSON string contains `status` set to `error`, an error type and message, and a null `file_info`. A nonempty suggestion adds `error.suggestion`. |
| Inline query | Preserve the full `content`, a bounded `content_preview`, metadata and `execution_context.query_time_ms`. |
| Database file | Pass the adapter's client path function. The file size is in bytes. The lowercase suffix determines the format, with an adapter default when absent. Use `execution_context.download_time_ms`. |
| Bibliographic file | Preserve the supplied format, client path and `execution_context.elapsed_ms`. arXiv previews use up to 500 characters. The OpenAlex, bioRxiv and PubMed file adapters use up to 1,500. |

The bibliographic session helper retries GET requests for these four adapters. The PubMed file adapter also allows POST. Keep allowed methods explicit for each provider. A failure to read a local preview yields an empty string. This fallback supplies display text only. Callers must still check the operation status.

## Literature searches and activity history

The standalone [PubMed](../../mcp_tools/tools/search/deepsearch/pubmed_search.py) and [arXiv](../../mcp_tools/tools/search/deepsearch/arxiv_search.py) tools return a JSON string. A successful response carries an encoded object in `content` with `query`, `count` and `results`. A valid empty search has `count` equal to zero and an empty list. A transport failure, an explicit provider error or an unreadable response yields a `QueryError`. Error messages omit the original exception, which may contain request parameters.

PubMed titles can span inline elements and an abstract can contain multiple sections. We keep their text in order and separate abstract sections with a newline. An issue year alone retains the historical January 1 representation for compatibility. This representation identifies the year only. A free-text `MedlineDate` is preserved if the issue year is absent. Both date fields are empty when the provider supplies neither value. For each batch use only the requested PubMed identifiers, keep the first usable record per identifier and restore index order. Each arXiv entry with a stable identifier or link is included at most once. Both tools cap the returned list at the requested positive limit. The two query adapters apply positive character limits to the abstract, accept zero for no truncation and reject negative limits before making a request.

Check [PubMed title markup](https://dtd.nlm.nih.gov/ncbi/pubmed/doc/out/250101/el-ArticleTitle.html), [abstract sections](https://dtd.nlm.nih.gov/ncbi/pubmed/doc/out/250101/el-Abstract.html), [publication dates](https://dtd.nlm.nih.gov/ncbi/pubmed/doc/out/250101/el-PubDate.html) and [arXiv error entries](https://info.arxiv.org/help/api/user-manual.html) when updating the parsers.

[Research history](../../src/agent/graph/research/search.py) and [citation collection](../../src/agent/graph/pi_retrieval.py) read the same [structured results](../../src/agent/graph/search_results.py). A request can succeed with zero records. The history lists sources that returned records if there were merged hits. Overlapping results can therefore credit multiple sources. A source label does not establish a unique contribution to the report. The legacy [multi-source list](../../mcp_tools/tools/search/source/literature_search.py) still combines available records and skips failed providers. The exported list functions `_pubmed_search` and `_arxiv_search` retain their empty-list fallback. Only the structured query APIs distinguish a failed request from an empty result.

## Verify changes

From the repository root, run the focused tests in the development environment.

```bash
python -B -m pytest -q tests/mcp/test_database_responses.py tests/mcp/test_retrieval_contracts.py tests/retrieval/test_literature_metadata_contracts.py tests/retrieval/test_search_outcomes.py
```

These tests check response keys, file sizes, Unicode previews, error handling, registration names and bibliographic request behavior with local fixtures. The cross-layer test reads declarations without importing providers. It cannot verify a running server, remote API availability or live provider quotas. When changing a wrapper, exercise its argument forwarding, denial path and normal result with a local provider double. Check both the public alias and the underlying name.

See also the [developer guide](../development.md) and [capability administration](../capability-administration.md).

## Parallel report searches

Section searches and report searches use [the same collector](../../src/agent/graph/pi_retrieval.py). It copies the request context into each worker, uses at most six workers per plan and collects responses for up to 120 seconds. It records each source in plan order, including timeouts and unavailable tools. The collector cancels queued calls at the deadline. An already running call can finish at its own provider timeout. Its late response cannot change the returned citations. This deadline covers the parallel collection stage only.

Only a confirmed empty list from every planned source permits the existing metadata fallback. A missing tool, permission denial, timeout or unusable response leaves the search incomplete. A partial search still returns usable references. The timeline distinguishes incomplete coverage, an empty search and context supplied by a restricted runner. The latter never enables a general search.

During a single search, an exact URL that has already been displayed does not occupy a second place in a different group. Literature results also use nonzero numeric PubMed identifiers and normalized DOI strings. Otherwise, identical unlinked records can be collapsed. The provider receipts remain separate. Titles alone cannot establish that two different linked articles are the same paper.

Run the restricted search and timeline integration tests with the graph dependencies and the async pytest plugin installed.

```bash
python -B -m pytest -q tests/rsi/test_scientist_evidence.py tests/retrieval/test_pi_search_delivery.py
```

## Provider and section boundaries

Use [provider_failed](../../mcp_tools/tools/search/provider_status.py) for explicit error flags, denial messages and failure statuses in provider control fields. Do not inspect the document title, abstract or snippet for words that indicate failure. Each provider still checks its own schema, valid completion statuses and empty-result contract. A successful HTTP response alone cannot establish an empty search.

- The web adapter records each attempted provider. An unavailable provider followed by a working one can yield useful citations with incomplete coverage. The [legacy web entry point](../../mcp_tools/tools/search/source/web_search.py) also accepts document lists and returns its original six fields. It has no channel for reporting missing providers. It matches a title and its URL together, ignoring case in the title, scheme and host. Case differences in a path, query or fragment may denote separate resources and are preserved.
- JSON providers may return unpaired Unicode surrogates or nonfinite numbers. The graph keeps the receipt as text and withholds only the affected rows from citations. These responses count as incomplete, even when no usable rows remain. A malformed record must not discard an independently usable reference or trigger the empty-search fallback.
- GitHub and Hugging Face share the [catalogue reader](../../mcp_tools/tools/search/deepsearch/_catalogue.py). A malformed row or an interrupted iterator leaves usable records intact and marks coverage incomplete. Provider authentication and request parameters remain separate.
- [Section identity](../../src/agent/graph/section_evidence.py) links repeated records by URL, DOI or PMID across queries within a section. The first displayed record represents all linked identifiers, including those discovered later. The checkpoint stores their hashes separately from the rendered text. Old unindexed rows and user-supplied context remain distinct. The history counts per-query hits. The report numbers unique section references.
- An exhausted search budget ends the current search. A started section retains its available references and states how many queries were skipped. The report states how many sections never started. The limit applies at query entry. A single search can still log several provider receipts. The local configuration may have no limit.
- [Chapter recovery](../../backend/web_v2/research_recovery.py) associates evidence with the original request. Changed evidence invalidates the chapter's earlier approval and preserves its history. Check incomplete and full reference lists separately.

Exercise these boundaries with the graph and provider dependencies installed. All providers in the following tests use local fixtures.

```bash
python -B -m pytest -q \
  tests/retrieval/test_web_receipts.py tests/retrieval/test_periodical_receipts.py \
  tests/retrieval/test_catalogue_receipts.py tests/retrieval/test_semantic_scholar_contract.py \
  tests/retrieval/test_html_search_receipts.py tests/retrieval/test_legacy_web_catalogue.py \
  tests/retrieval/test_regulatory_receipts.py tests/retrieval/test_pi_search_delivery.py \
  tests/retrieval/test_section_identity.py tests/retrieval/test_section_search_coverage.py tests/retrieval/test_search_utf8_delivery.py \
  tests/retrieval/test_pi_budget_delivery.py tests/retrieval/test_report_evidence_status.py \
  tests/agent/test_session_backend_close.py tests/agent/test_session_store_edges.py
```
