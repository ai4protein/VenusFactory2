# Reproducibility and limits

## Sequence of checks

The [source files](sources.md) are a frozen retrieval study from a single provider. A local Git commitment `9f276afea0bc1419d96cc6d741aa5be8754243a6` fixes the [protocol](PROTOCOL.md), cohort construction, model interface, training driver, analysis and primary unit tests. The nine-method cohort was constructed after this commitment. The second commitment `a4c0a6f4f3cf7a71cb3a94cb56c3391cc3273c70` fixes the [secondary analysis](secondary.md), including overlap handling, while requests were still being collected. Neither local commitment establishes third-party blinding. The public ranking files and later numerical question scores were accessible on the analysis computer.

All model arms used the same restricted desktop interface. Each request contained an instruction, the incumbent's parameters and either a summary of previous blocks or an empty history. The archived [dispatch](dispatch.json) identifies the source files, assignment of families to triples, omitted families, direction of each ranking change and physical model slots. Within each chain the first request is shared by all three model arms. If a request fails after reservation the pending record prevents a fresh attempt from silently replacing it. Returned policies must pass a strict JSON schema. The response is never executed.

### Arithmetic and source checks

An [independent reconstruction](../../../scripts/evidence_lab/check_attribution_corpus.py) verified all 6,057 top-20 hit counts over 673 questions and all 570 family assignments. The comparison used a graph traversal, independent text matching, a rescaled BM25 calculation, squared cosine scores and rational rank fusion. All counts matched. Shared reference identifiers link questions even if the bridging question falls outside the term screen.

Within the protocol's time windows, 363 questions belonged to development, 255 to evaluation and 55 to mixed families. Evaluation used 80 disjoint triples from 240 of the 241 later-only families. Each triple uses two families for the checks and one for the outcome. Six model paths and 14 proposed ranking changes share each of the same 80 outcome families. Scores generalize only under assumptions about that population. Weak dependence between families can remain even after direct duplicate removal. The intervals account for variation over chains and triples, conditional on the proposed ranking changes.

Of the 51,000 later candidate positions, 3,243 matched an earlier reference or candidate by PMID, DOI or normalized title. Removing them affected 183 families and left 47,757 positions. The identical matching procedure found no direct contact with earlier aliases in the remaining pool. All 255 questions retained at least 20 articles. The 58 later reference occurrences found among earlier candidates remained in the denominator. This test changes what each method can retrieve, so it does not isolate the effect of article overlap alone.

The nonzero structure of the shuffled control can be measured directly. Among the 790 example slots preceding each final prompt, the correlation between aligned and shuffled delayed gains after centring within triples ranged from −0.148 to −0.051 across the six partitions. The shuffled arm retains the exact marginal gains in each triple. A model can also learn indirectly because every admission decision uses real development signals. This comparison asks about the added value of outcome correspondence conditional on access to that decision process.

## Software verification

The [integration test](../../../tests/rsi/test_attribution_end_to_end.py) injects a transport exception and an invalid response into a synthetic four-generation study. It seals receipts, retains both failures, reproduces the scores with two implementations and rejects an altered aggregate. A missing token count remains unknown. Other tests cover linked questions, conflicting article identifiers, incomplete candidate pools, strict parameter types, altered budgets, ties, leakage across time windows, the decision to reverse a rule and separate accounting for actions and final choices.

The final Linux run on Python 3.12.16 passed 658 targeted tests, with two optional ASReview tests skipped. It covered Scientist research, historical decisions, model access, Agent, Researcher, web sessions and selected API routes. The Windows run on Python 3.14.3 passed 208 tests including both ASReview checks. Each run also passed 126 subtests, counted separately. The suites overlap and their totals cannot be added.

These research-only modules leave the production strategies, deployment directory and manuscript unchanged. The checks test selected application paths. They do not constitute a production launch or independent scientific replication.

## Usage and replay

The desktop client reported 60 completed requests with 869,091 input and 45,827 output tokens. The total of 914,918 includes 400,896 cached input and 39,287 reasoning output tokens. The first six shared requests used 88,203 tokens. Subsequent linked, shuffled and current-rule requests used 279,148, 280,387 and 267,180 respectively. The empirical learner made no model requests. There were 240 reconnect notices and 60 HTTPS fallbacks. All receipts had complete usage, and no attempt failed. All rejected, reversed and harmful upgrades remain in the history. The client version was `codex-cli 0.180.0-alpha.5.1`. We requested `gpt-6.3-astra` with `ultra` effort. The reported data do not independently identify the model served or its monetary cost.

The independent implementation reconstructed 96 path decisions including empirical transitions and the shared first round. The maximum absolute difference from the primary score table was 2.23 × 10⁻¹⁵ or less. All 17 steps in the offline suite passed on Linux. The previous two collections used [102 additional requests](../screening-study/validation.md). Across the three collections there were 162 physical calls and 2,484,462 reported tokens.
