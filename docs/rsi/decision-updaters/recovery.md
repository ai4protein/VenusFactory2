# Resuming the identifier pass

The [second pass](identifiers.jsonl) stopped twice on leaf 37 (first
pass range 58). All eight requests failed with server errors. Split
the interval into two via the original midpoint routine. The [child
requests](subranges.jsonl) returned 89 and 328 rows. Their concatenation
passed the original membership check for all 417 records. The following
restart stopped locally because the resume check expected the receipt
type of a single request. It made no request for the next leaf. The
check now recognizes both types. All three stops remain in the ledger.

For repeated failures, permit subdivision only after four consecutive
unsuccessful attempts for the same request followed by a stop. Keep the
request and response digests, order, page numbers, predecessor and
counts of both halves. The parent receipt uses the original request
digest to identify the intended window, never as evidence that a
request succeeded. Require exact equality of the original projected
multisets before accepting the combined window. This is the same test
as for unsplit windows. The [identifier correction](identifiers.md)
describes which fields are checked.

Local projection reassembles and hashes the saved child projections
before scoring. Offline reproduction checks child and parent receipts,
not the text or identities of articles, which are not distributed.
No retries of an author request are authorized by source recovery.
