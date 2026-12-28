# Sampling for an experiment on updating decisions

## Records and limits

We study the work of planning a literature review. For a group of
articles, can an earlier audit improve the next choice of a procedure
that estimates how many database records carry particular links? A hit
is a Y in a field of a Europe PMC lite record at retrieval. No assertion
is made about the accuracy of the links, the contents of a paper, or the
status of the index at publication. No molecular or medical information
is a prediction target.

The [first search](scout.jsonl) probed counts in 2007 to 2010. The
2007 check raised ValueError before returning an accepted count. The
other years returned counts only. An initial edit of the second count
script failed to compile because of a quotation mark, before any request.
The [revised search](filtered.py) limits the earlier search to records
marked as non-open, excludes reviews and filters the two protein terms
from titles. It also permits indexing in the following calendar year.
On the [first page](filtered.jsonl) of 1,000 records from 2007, 479 had
hasLabsLinks, 148 had hasDbCrossReferences and 895 had hasReferences.
Only three had hasTMAccessionNumbers and seven had hasSuppl. Choose
the first two fields for writing and development, and reserve
hasReferences for a possible later transfer. Exclude 2007 entirely.
The other three counts each requested one record but recorded no flag
values. The year 2009 returned 54,935 hits.

Collect only the 2009 development frame. Use [this search](intake.py)
in nonoverlapping windows of publication dates, bisecting large windows
until every accepted leaf fits one response. Bisect the indexing interval
for an oversized single date. Match child counts with the reported
parent and match the aggregate with the original count. Stop on any
missing results. Preserve every request failure.

A [prior open access frame](../catalog-review/PILOT.md) and
[title indexing sample](../review-inheritance/TRANSFER.md) cover parts
of these years. The filters and [review exclusion](../bibliography-review/FRAME.md)
reduce overlap. We cannot rule out earlier exposure through other
queries, article versions, changes in indexing or pretraining. Claim
separation only for defined groups within this experiment. The
[previous failed screen](../program-audits/README.md) remains closed.

## Assignment

Hash normalized keys locally. Remove all copies of globally repeated
article identifiers, nonempty titles, DOIs and PMCIDs before exclusions.
Require a usable title and an eight-character ISSN after punctuation
removal. Reject the normalized title words protein and proteins and any
record without the non-open status. Publication is in 2009 and first
indexing in 2009 or 2010. An ISSN is a grouping unit, not a guaranteed
independent publisher, scientific topic or author group.

Assign an entire ISSN by SHA-256 of ASCII adapt-issn/ and its normalized
lowercase value, interpreted as an integer modulo eight. Use zero for
fitting title models and one through four for development. Discard
projections and responses for the other residues. Do not retain the
third flag outside fitting. On fit and development require strictly
binary responses for all requested fields. Process only word features
from the [fixed title projection](../revision-calibration/title_models.py).
The temporary cache of hashes and features is private. No article text,
article ID, author or feature key will be given to writers or released.

Order fit records by SHA-256 of adapt-fit/ and the article digest.
Within each development ISSN use publication date then SHA-256 of
adapt-time/ and the article digest. Use the first 16 records as one
episode when at least 16 are available. Do not refill exclusions.
Count same-day boundaries. This is a retrospective sample split.
Reconcile both rosters independently. No training, tabulation of
development responses or search for promising subgroups until the
comparisons and support criteria have been fixed.
