# Correcting the journal identifier parser

The original 187 accepted range responses reconciled to 54,935 source
records. Both roster implementations agreed on only 194 fitting records
and ten eligible development journals. This allocation failed before
fitting or inspection of any study flag or outcome. Keep the failed
[receipt](ranges.jsonl) and do not score that allocation.

The original parser removed punctuation from the **entire field** and
validated it as one ISSN. This rejected 53,534 records. An independent
[field probe](field-check.json) on the same 539-record search window as
the earlier date check found 14 single, 524 double and one triple ISSN
field. Multiple identifiers were separated by semicolons. The response
digest differed from the initial date check. We do not infer unchanged
articles from the count.

## Correction before opening any study outcome

Use only the previously accepted single-page leaves. Retrieve them
again, retaining all errors and comparing each leaf with the first
pass. Require an identical multiset of projected records under the
original parser, including the key, title and identifier digests,
eligibility and dates. A different order does not change membership.
Preserve the original search and all exclusions. Use the newly returned
flag snapshot consistently. Do not substitute individual records or
impute missing fields.

Split the ISSN field at semicolons. Drop empty segments, then normalize
and validate each remaining segment exactly as in the initial parse.
Reject the entire field if a nonempty segment is malformed or the field
is empty. Use the lexicographically first normalized ISSN in a set,
independent of order. Apply the original adapt-issn/ digest and modulo
allocation to that identifier. A single valid identifier always retains
its prior assignment. If a constituent identifier occurs under two or
more canonical identifiers, exclude **all** rows of each affected
canonical identifier, even if a particular row shows no conflict.
Check lack of overlap by every constituent across the resulting groups.
Keep all rows in global duplicate counts. No outcome can affect this
assignment. The checks on number of journals, opportunities, parent
rules, action costs, treatment manipulation and headroom are unchanged.

Use the same mapping and check all component identifiers against this
inventory before any future transfer. This correction only diagnoses
the new study's within-sample assignment. It does not establish
independence from all earlier literature.
