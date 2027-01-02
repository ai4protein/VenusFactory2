# Identity, timing and allocation

The [sampling plan](SAMPLING.md) fixes the records and years, vocabulary,
order of queries, roles, evaluation rules and decision thresholds. The
[original allocation](../revision-alerts/PRIOR.md) gives the matching
algorithm. This document specifies its implementation for the new dates.

## Historical contact

Match normalized titles, title variants and DOI aliases across all returned
versions, including published article identifiers. A group is the transitive
closure of shared keys. Exclude every group with a match in the 24 earlier
inventories and every group containing more than one candidate. Retain
unassigned and rejected entries in the exclusion inventories. Apply
the same group exclusion to any work repeated in one response. Confirm
the full partition by union and by independent traversal.

The 22 historical sources from the [first attempt](../revision-alerts/FIRST.md)
are accompanied by both complete intakes. The biochemistry and biophysics
inventory contains 186,870 distinct aliases. The new exclusion set contains
201,714 distinct aliases from **all** 22,555 works in molecular biology and
cell biology. These are counts of alternate identity keys. They exceed
the paper counts. The new set uses only the existing contact query
identified in the [prior study](../revision-alerts/development_trace.json).
Neither membership in the earlier test split nor its outcomes enter this
operation. The current calendar omits 2020 first versions even when their
metadata were retrieved to verify earlier follow-up.

## Ordering and time

Use version one to assign each eligible paper to one field and a date.
Require nondecreasing posting dates with increasing version number.
Use the original deterministic order with prefix `alert36`. The first
floor(2n/3) eligible bioinformatics papers ordered by `fit` from the first
nine months of 2019 supply the initial estimates. The remaining papers
constitute a library of completed observations for the four 2023 waves.
The waves start at zero-based day offsets 0, 45, 90 and 135. Stop before
day 181. Within each wave take the first 64 by `wave` or all available
papers if fewer. Never use unselected teaching candidates for evaluation.

For each field and each of the 30 months beginning January 2024, sort by
`holdout` and take min(16, floor(n/2)) targets. Other candidates from these
months and papers designated as earlier observations in the sampling plan
can serve as support. Group ordered targets by fours, starting a new group
each month. Use the same six strata and select four distinct days per
group. The posting date plus 180 days must strictly precede the first
day of that month. Reserve each selected observation for its group alone.
Keep the last partial group. Any missing support stops evaluation.

Independently reconstruct allocation with eligibility dates, not version
outcomes. Check counts, calendar windows, exact order, group sizes, disjoint
roles, timing and unfilled groups before opening the development partition.
The [same admission rules](../revision-alerts/ADMISSION.md) apply.
