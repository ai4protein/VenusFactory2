# Citation format pilot

Use 64 journals exclusively for the pilot. Select 32 with at least four
screened articles in 2018 through 2020. Then select 32 different journals
with at least four articles in 2021 through 2024. Order eligible journals
and articles by the salted SHA-256 rankings in [format_pilot.py](format_pilot.py).
Take one article per journal. Exclude all 64 connected journal components
from subsequent development and evaluation, including retrieval failures.
Do not score a ranker or determine an authoring condition from these papers.

Lock the preceding steps, the list of request commitments and the parsing
procedure before the first XML request. Record the number of published
titles retained from each bibliography and the number of distinct
paragraphs with separable citation targets at prespecified thresholds.
These counts inform feasibility and the size of later evidence panels.

## Documents and contexts

Request article XML from Europe PMC only for records in the open CC BY
frame. Verify a CC BY URL under article-level permissions, MED and PMC
identifiers, DOI, an overlapping ISSN, at least one author signature and
publication years within 2018 to 2024. Restrict to research and review
articles with a narrative body. Do not store XML. Filter unsafe or
oversized input. Use a single client with at most three outstanding
requests and at least one second between starts, a slower rate than
the search protocol. Stop on access denial or rate limiting. Respect
bounded retry delays and keep every attempt, including interruptions.
No document receives more than three attempts.

Require 12 to 200 distinct retained reference titles. Omit short and
very long entries and remove all owners of duplicate identities.
Extract paragraphs in introductory, review and discussion sections.
Do not extract method sections, tables or figures. Remove cross-reference
text, URLs, numeric labels, years, common words and known reference
surname words from the context. Require a single bibliographic
cross-reference target. Exclude clusters and ambiguous links. Bound
each context by adjacent references and use up to 26 words on the
left and 12 on the right. Require six retained words. Take the first
eligible, previously unused target in each paragraph. Use a paragraph
at most once. This limits the task to explicitly structured citations.

[Article permissions](https://jats.nlm.nih.gov/publishing/tag-library/1.4/element/permissions.html)
and [cross-references](https://jats.nlm.nih.gov/publishing/tag-library/1.4/element/xref.html)
are interpreted in their JATS context. The question is more restricted
than open-corpus [local citation recommendation](https://aclanthology.org/2020.sdp-1.11/).
Only entries from the citing paper's own bibliography are candidates.
A recorded link is evidence of a citation decision. The task does not
establish evidence quality or author intent.
