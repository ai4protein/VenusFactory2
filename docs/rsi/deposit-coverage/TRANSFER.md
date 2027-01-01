# Test of decisions on a different bibliographic service

## Fixed procedure

The two Europe PMC assessments are the primary experiment. This test uses
a [separate Crossref sample](SAMPLE_PLAN.md). Begin only after the complete
[authoring ledger](../evidence-availability/BUDGET.md) has closed.
The original protocol and the external protocol have separate decisions
and labels. No scoring result from one determines whether to run the other.

Fit the [same four references](../evidence-availability/FORECASTS.md) and
the fixed and empirical Bayes corrections from the Crossref fitting journals
alone. Keep the same numerical units and transform byline and title counts
as in the original experiment. Apply the same bounded year coordinate
`clip(year − 2024, −1, 1)`, now a constant of +1. Its coefficient cannot
distinguish articles in this sample. Verify all features independently.
The published year, article type, order of the byline and treatment of
initials need not agree between databases.

Retain all 36 proposal histories, with the shared 12 initial drafts and
their four editing opportunities per condition. The first four lookups
in each assessment journal supply the only within-journal evidence. Use
the original rotating menus and inheritance rules. Save every forecast
and decision at G1–G5 and confirm them with the original independent
reader. Then obtain the flags for the final four articles per group.
Recompute their scores both ways. Stop on any inconsistency. Release
numerical records, individual costs in the [original units](../evidence-availability/MEASURES.md),
aggregate actions and decisions. No coverage score may be used to alter
a rule, select a generation, choose a sample or allocate another call.

## Interpreting the contrasts

Apply all 37 [original comparisons](../evidence-availability/COMPARISONS.md)
on the new task, keeping their margins, direction and family requirements
of 19, 9 and 9. The uncertainty analysis again crosses writing block with
journal group and uses 50,000 paired PCG64 resamples, now with seed 300041.
Use identical draw order and quantile interpolation. Record sensitivity to
dropping each block and all journals with repeated name strings in the
fitting set. The within-journal screen already conditions on no match.
Also count exact and abbreviated contacts as specified in the sampling
plan. Preserve the original minimum number of distinct journals with
opportunities in each direction when describing action-specific gains.

The same member may deposit hundreds of journals. Treat each member as
a cluster in a second analysis. Order members by the first occurrence in
the assessment list. Draw 12 blocks with replacement, then as many members
with replacement as there are distinct assessment members. Use 50,000
paired PCG64 samples with seed 300042 and 64-bit indices. Each member draw
includes all its journals. Divide by the number of included journal
occurrences times 12 so that the point estimate still weights journals
equally. Use two-sided pointwise 95% intervals with linear interpolation.
Report the largest member's share and the range of estimates after omitting
one member at a time. With one member omit the range. Record the number of
members that also contributed to the fitting set. The programs cannot use
the member identifier.

For evidence of external transfer of a family require all its original
comparisons on both Europe PMC tasks and all its comparisons under both
uncertainty calculations here. Require at least 20 distinct assessment
members for this interpretation. Fewer members allow description only.
Pointwise intervals are conditional on the observed fitting data, one
sample of journals, one writing experiment and a common metadata snapshot
per database. This comparison cannot separate the effect of database,
calendar year and selection of other journals. It cannot establish general
research autonomy or a benefit in protein engineering.
