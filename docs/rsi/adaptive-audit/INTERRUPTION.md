# Interruption during the added collection

The first [additional collection](EXPANSION.md) stopped at 12:01:38 UTC on 30 December 2026. The [complete ledger at the stop](stopped_01.jsonl) has SHA-256 9229db7353e6e6b7cbe7ade57c36ce579fd0132260c86d705f1e9f698c0c041a. It contains 45 verified files through 749 and three transport failures while requesting the checksum for file 750. The final exception was a TLS handshake EOF. No HTTP status was recorded and no response for that item was accepted. The local diagnostic log has SHA-256 c15cd421b6ea1f377fea015297d2ec66cba65a8b601b73671e995356b9a6aa6b.

## Decision made after interruption

Start a new collection session after a pause of at least ten minutes. This is a transport amendment. Three further attempts at the same checksum are possible within the unchanged reader. Retain the failed session and the original limit within each session. The [recovery](collection_checkpoint.py) applies only to the exact ledger above. A refusal, rate limit, missing item, received payload or failed integrity check cannot satisfy its preconditions. The original reader verifies all 45 completed entries and corresponding checksums before creating a new working ledger from those entries. The reader must restart at the same checksum. File numbers, checksums, source, delay, eligibility, analysis and writing limits are unchanged. No scoring or model generation had begun.

## Accounting

The ledger of the interrupted session remains complete. Its last six events are three start and failure pairs. The earlier events are a shared prefix. To count all requests exactly once, concatenate that full stopped session with the new ledger after the shared prefix. The public check verifies the restart time, identical prefix and first new request, then includes all failures in its event counts. Run `python collection_checkpoint.py --check 9229db7353e6e6b7cbe7ade57c36ce579fd0132260c86d705f1e9f698c0c041a` after collection. The sample size is independent of the number of transport attempts.
