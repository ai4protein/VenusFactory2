# Screening journals for a fifth decision

The experiment concerns masked citations in a separate sample of
protein-related publications. Its endpoint concerns decisions about
bibliographic retrieval. The sample spans the same calendar years as
the preceding experiment. It is a transfer test across articles and
journal components, without a claim of observation in future years.

## Which histories count

The [previous screen](../citation-feedback/screen.py) and every
recoverable component of its [identity inventory](../citation-feedback/COVERAGE.md)
still apply. Retain that inventory's documented gaps. Restore the
previous journal assignments before recomputing any components. The
[archival check](history_guard.py) uses the complete earlier metadata
frame and the archived identities of every preserved article design,
including articles with fewer than eight contexts and articles not
selected for scoring. It verifies the design digest without reading
any outcome position. It does not infer missing identities from
journals, outcomes or program scores.

Keep four separate historical indicators for journals in the title
frame, including those in the format pilot, the formal schedule, the
request ledger and the accepted pairs. Pilot and scheduled journals
are excluded completely. Earlier metadata presence alone does not
indicate that a journal was used in the experiment. Track that presence
in the remaining roster. Keep an indicator for a component with no
earlier metadata at all.

## Admission

1. Reconcile the annual counts and both page ledgers under the
   [date amendment](RECONCILE.md). Require a Boolean withholding
   flag for every row. Never retry a completed request. Check all
   annual and page ledgers for a new attempt after any success.
2. Rebuild a single journal graph over **all** rows from both frames.
   Every nonempty normalized journal title and valid ISSN on a row
   belongs to one component. Include ISSNs found on preserved article
   projections, even on unselected papers. Propagate historical roles
   from article membership to these final components. Do not compare
   independently assigned component numbers. Do not join authors by
   coauthorship.
3. Exclude every withheld row and every row that lacks the article
   identity, date or journal fields required by the previous screen.
   Reject every occurrence of any repeated MED identifier, PMC identifier,
   DOI, Unicode title or ASCII title in the new frame, including a
   duplicate of a withheld item. Exclude any match under any of those
   five fields to the entire title frame, and every match under the
   recoverable older inventories. Exclude an article if its MED key
   appears among earlier citation targets. Also exclude every component
   containing a pilot or a scheduled journal from the title frame.
   Record counts of overlapping reasons as well as sequential losses.
4. Close the graph again with new XML serials and target aliases before
   pairing. A title or DOI projected with a different namespace cannot
   be compared by adding a prefix to an already hashed string. Compare
   such aliases only where compatible representations can be calculated.
   Explicitly report gaps in identity coverage. Prevent all known author
   and target overlaps, including bridges from rejected records, before
   assigning evaluation roles.
5. Report eligible components with at least two distinct dates in 2018
   through 2021 and in 2022 through 2024, with their intersection and
   the corresponding metadata-only and new-journal counts. Do not
   interpret eligibility as a sample size or power estimate.

This step stores a private roster and a public summary of counts and
commitments. It makes no article requests and assigns no outcomes.
The extraction schedule, role allocation, fifth proposals, control
comparisons and decision criteria require further commitments.
