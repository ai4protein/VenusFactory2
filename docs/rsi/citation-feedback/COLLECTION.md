# Cohort collection before evaluation

Two eligible papers from one connected journal form a unit. Each must
supply eight different masked targets, one per paragraph, to provide
four equally sized panels without reusing a target. The earlier paper
supplies an initial and a separate follow-up panel. The later paper
supplies a new panel and an answer set. The registered reuse condition
can deliberately consult the initial panel again. That operation must
never be described as obtaining additional information.

## Frame and assignment

Use [the earlier exclusions](COVERAGE.md) and the [format pilot](FORMAT.md).
Remove all 64 pilot journals including the [second source check](CLOUD.md).
The early period is 2018 through 2021 and the late period is 2022
through 2024 by first publication. Only permit a journal-period with
two or more distinct first-publication dates among screened articles.
Assign a journal that qualifies for both periods to early with probability
0.4 by a deterministic threshold on a prefixed SHA-256 value of its
component. Otherwise use its only eligible period. The 0.4 choice
balances capacity between the early development waves and a larger
later evaluation. No scores enter the assignment. This design tests
transfer across both journals and periods. It cannot isolate either
change by itself.

Use only the public NCBI PMC Cloud Service .1 edition. The cloud
format pilot met all prespecified availability conditions. Verify
the requests, XML, permissions and parser using exactly the same
procedure. Do not replace an unavailable article by another edition.
The [projection](SIMILARITY.md) produces numerical features and a
separate answer key. Do not open the keys at this stage.

## Deterministic pairing

1. Order journals and, within journal, at most ten papers by prespecified
   hash keys. Visit one additional paper per unresolved journal per round.
   All ten rounds of the early period precede the late period. Process
   a round in fixed journal order after each request has resolved. Log
   every attempt. A failed request takes one article slot, with at most
   three attempts at the same object. Do not cross over to another source.
2. Among articles passing the XML checks require eight valid contexts.
   Reject a known author overlap or serial match with previously selected
   units. Both papers must have recorded author signatures, distinct
   dates and disjoint author signatures. A signature is an ORCID or
   the combination of normalized surname and given names with at least
   three characters in the first given name. These keys may conflate
   names and miss aliases. Extra ISSNs are checked from the XML.
3. Compare each additional candidate against earlier eligible papers of
   this journal in queue order. Recheck conflicts that may have arisen
   while other journals were selected. Process the earlier paper first.
   Order target paragraphs by a hash of the article key and paragraph
   position, without looking at any retrieval score. Skip targets that
   match a previously selected target by normalized title, DOI or MED
   number where available. Also exclude MED-identified targets in the
   entire screened pool. Continue until there are eight different targets
   per paper. No target may occur twice in the selected sample.
4. Accept the first admissible pair, lock membership and stop collecting
   that journal. Log article exclusions and unsuccessful comparisons
   separately. A paper can participate in multiple comparisons, so these
   counts have different denominators. Do not exclude additional pairs
   on the basis of model scores or choices.

The two periods use disjoint journal components, measured author signatures
and identified citation targets. Reference lists, publisher organizations,
text similarity and unlinked aliases may still overlap. The public
release relabels publisher names with anonymous indices for later
sensitivity analyses. Missing publisher keys remain unknown.

## Steps and limits

Commit the source and [series lock](series.lock) before making requests.
The public [schedule and checker](check_series.py) verify the flow of
slots, attempt and failure accounting, disjoint article requests, early
and late journal ownership, terminal membership and paragraph positions.
The additional private check reconstructs the schedule and exclusions
from protected identifiers. It rebuilds the projected feature hashes
without reading an answer. The integration test uses a mock service
and forbids reads of the answer directory during collection and replay.

The formula for writer support, scientific endpoints, controls and the
policy assessment must be fixed before their respective outcomes are
opened. A passing cohort check alone does not qualify a decision rule.
No production path consumes the survey results.
