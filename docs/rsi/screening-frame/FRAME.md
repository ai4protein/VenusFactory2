# What the archived workbook can establish

The publisher's landing page describes 89,884 judgments for Level 0.
A metadata request to the publisher's supplement returned HTTP 503,
as did the later file request in [the roster log](roster.jsonl).
The [PMC open-access copy](https://pmc-oa-opendata.s3.amazonaws.com/PMC3314711.1/1471-2105-12-482-S4.XLS)
has the matching DOI in its [article metadata](https://pmc-oa-opendata.s3.amazonaws.com/PMC3314711.1/PMC3314711.1.json).
The [workbook layout](layout.jsonl) has one worksheet, two columns
and 65,536 rows. Its first column is headed PMID. The [identifier
projection](roster.json) yielded 65,535 valid and unique article numbers,
24,349 fewer than the published description. No spreadsheet outcome
column was used for that count.

Use only this explicitly incomplete frame. The file size and dimensions
do not explain which articles are missing, whether the omission depends
on the judgments or whether another edition contains more records.
Any result on this frame is conditional on recoverability. Do not infer
its class proportions from those of the reported collection. Do not
treat this as a complete or independently verified sample.

The projected identifiers are ordered by SHA-256 of ASCII
vf-frame-order-01/ followed by the decimal identifier. For each block
of up to 300, permit four attempts, logging the state of each request
and waiting at least one second between blocks. Use the first publication
date with strict ISO syntax and year between 1800 and 2026. Do not assign
the date of an adjacent record. Normalize DOI by case folding and removal
of resolver prefixes, trimming surrounding space. Cache only dates and
digests of nonempty keys for resumption, outside the source tree.
The article numbers, sheet positions, DOI strings and article text are
not part of the cache. Do not distribute the temporary cache.

The earlier [overlap work](../judgment-support/README.md) also involved
historical inventories for which public totals alone do not establish
membership. The four-source audit in [the plan](PLAN.md) is deliberately
scoped. It cannot certify novelty relative to the entire project.
