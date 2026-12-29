# Whole-journal allocation before forecast or outcome inspection

The [eligibility summary](overlap.json) gives 309 and 165 journals
with at least 20 retained papers. All 83 journals qualifying in both
periods go to the later period, which otherwise has 82 unique
journals. The result is 226 earlier and 165 later journals. Assign each
of these in its eligible period only. No other article from the same
journal can enter any fit or test in the other period.

Stratify each period by prior journal exposure as defined in
[sampling](sampling.md). Within a stratum sort by the SHA-256 digest of
transfer-role/ followed by the canonical journal digest. Count from one.
Use odd positions for the frozen comparison and reserve even positions
for new authorship. Concatenate unexposed then exposed for each role.
This gives 114 earlier journals (47 unexposed) and 83 later journals
(3 unexposed) for this experiment. The 112 and 82 remaining journals
do not enter its fitting or scoring. These numbers are far below some
[precision estimates](precision.md). Retain every test and criterion
in the [analysis plan](design.md), regardless of realized support.

A journal that never qualifies contributes to title estimation only.
Use its sole nonempty period or, if present in both, assign it to
the earlier period for an even SHA-256 integer of transfer-short/
followed by the journal digest and to the later period otherwise.
Use all retained articles from these journals in the assigned period,
sorted by SHA-256 of transfer-fit/ followed by the article digest.
Fit the two logistic title estimators separately in each period and
check both against independent implementations before scoring. This
is a retrospective within-period fit with disjoint journals. It can
use later publication dates than some test articles.

Use the first 20 ordered articles per assigned test journal. The
[allocation](schedule.py) commits to the complete list of roles via
one digest, to the two anonymous panels separately and jointly, and
to their counts. The public replay starts with the anonymous panels.
The original pseudonymous projections required to rerun assignment
remain local. Terminal labels in the sealed panels are masked before
any program decision. Commit the choices before releasing scores.
