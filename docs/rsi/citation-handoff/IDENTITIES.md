# Bibliographic identity acquisition

The annual [counts](numbers.jsonl) total 318,635 records. Commit this
protocol, the collection code and the lock before requesting any page.

Place non-overlapping intervals in increasing date order within each year.
For the initial grid use the largest integer number of days, capped at
ten, with an average of at most 740 records based on that year's
observed total. Never use fewer than one day. Shorten the last interval
to end at 31 December. For each interval request one lite page of 1,000
results. An interval with more than 1,000 results is divided at the
integer midpoint and both halves replace the parent for membership.
Do not substitute another request for a failed page. Stop on unresolved
transport failures, denials, irreconcilable totals, an oversized single
day or parser errors. The bounded single-client rules in the
[population protocol](POPULATION.md) remain in effect. A resumed run
cannot start a fourth attempt, repeat a completed page or omit one.

Use the same [identity projection](../citation-feedback/identity.py) as
the title frame. Save no response body, title, abstract, author name,
query context or journal name. Retain only the identity projection in
a separate private directory. Commit its ordered per-page byte digests.
For every parent require equality between its total and the sum of its
leaves. Require all annual totals to reconcile with the initial counts
and every request start to have a recorded terminal event. A mismatch
requires an explicit new decision before acquisition continues.
The public replay checks the schedule and ledger. The private replay
also checks each retained file and its row count. These validations
cannot verify that a later live index will give the same result.

Restrict this stage to identities. A subsequent screen must check
publication identities and journal linkage against the whole preceding
title frame as well as the recoverable older inventories. No answer,
candidate feature or model request is part of the present collection.
