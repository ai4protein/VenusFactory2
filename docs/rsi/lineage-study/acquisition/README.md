# Citation survey receipts

The [survey protocol](PROTOCOL.md) fixes two disjoint document
inventories for a citation recovery test. Both use Europe PMC and the same
sampling design. They do not constitute independent research domains.
Membership in a recorded bibliography is a positive observation. Absence
from that bibliography does not establish irrelevance. Shared themes,
related articles, model pretraining and missing historical titles can
survive the identity checks.

## Scope of verification

- [plan.json](plan.json) binds the historical union, protocol, sampling and
  ranking code, rank weights and source receipts before either search.
  An identifier can remain blocked when its historical title is absent.
- [pilot.json](pilot.json) applies the stronger collision rules to the
  earlier 600-review samples from 2023 and 2022, omitting their own
  retrievals from the history. They retain 86 and 84 complete groups.
  This feasibility check used identities alone.
- [source.jsonl](source.jsonl) records the single public supplement
  request. [selection.json](selection.json) binds both ordered samples
  after search and before bibliography acquisition. The public record
  contains only counts and digests for those samples.
- [requests.jsonl](requests.jsonl) pairs each Europe PMC request with a
  response or failure using the digest of its canonical HTTPS URL and
  its attempt number. Times are local UTC readings. A worker timestamps
  a completion before waiting to write it. Across concurrent workers,
  completion timestamps can appear out of order. Each response must
  follow its own request. Request starts are serialized.
- [inventory.json](inventory.json) records the retained counts and
  exclusion balances. A repeated occurrence within a review counts once
  as a duplicate even when its title also conflicts. Conflicting identities
  are then excluded. A dropped review still contributes to collision
  detection.
- [verification.json](verification.json) compares an independent
  implementation of title normalization, sampling, grouping, tie order
  and exclusions to the primary inventory. Both implementations share
  the historical union and validated input reader. The acquisition audit
  has no access to numerical outcomes. The optional panel auditor later
  recomputes all five ranking components, reciprocal rank fusion and
  top-ten citation credit.
- [public_manifest.json](public_manifest.json) binds these public files
  and the survey scripts and tests by SHA-256 over UTF-8 with LF. It
  contains no raw PMIDs, titles, individual annotations or full texts.
  The hashes detect drift against a retained copy. They do not provide
  third-party timestamps or independently authenticate the original API.

## Reproduction

Run from the repository root. These two commands need only the checkout
and the Python standard library.

~~~sh
python -E -S -B -X utf8 -m unittest discover -s tests/rsi -p 'test_lineage_corpus*.py'
python -E -S -B -X utf8 -m scripts.evidence_lab.lineage_corpus_publish
~~~

With the original local work area and its historical caches mounted as
siblings of the repository, the following commands reconstruct the
inventory and run the second document audit offline. Use the locked
Unicode database and LF source files.

~~~sh
python -E -S -B -X utf8 -m scripts.evidence_lab.lineage_corpus_fetch --verify
python -E -S -B -X utf8 -m scripts.evidence_lab.lineage_corpus_check
~~~

The cache root is `../lineage-corpus-validation`. Its `history-private`
and `pages-private` directories hold projected metadata. Its `public`
directory holds the original aggregate receipts. No executable code is
loaded from the cache. The inventory API is
`lineage_corpus.build(folder)`. A supplied panel is required to activate
numerical checks in `lineage_corpus_check.verify(folder, panel)`. No
command above opens an outcome panel.

For provenance, the one-time sequence in a new workspace was
`lineage_corpus_history --project`, the offline historical checks,
the archived pilot via `lineage_corpus.pilot()`, then
`lineage_corpus_fetch --lock`, `lineage_corpus_fetch --fetch` and
`lineage_corpus_publish --publish`. Modules are under
`scripts.evidence_lab`. The pilot is written once using
`lineage_corpus_history.save(ROOT/"public"/"pilot.json", pilot())`.
The public metadata service can change. A new retrieval does not
reproduce the original evidence or justify replacing a failed request.

## Preflight corrections

An initial offline check used the digest of the retained BC6PM subset
against the entire 5,509-document bibliography. It stopped on the mismatch.
The full bibliographic identity digest replaced the subset digest before
the first Europe PMC request. Both are preserved in the plan. Replacing
the new constant with the earlier one reproduces the method hash of the
single supplement projection. No supplement retry was needed.

Two synthetic test fixtures were corrected during implementation. One
counted only an identical duplicate and overlooked a second occurrence
with conflicting text. A later chronology fixture lacked the request
phase required by the revised audit. Neither correction changed the
sampling or ranking code.
