# Journal history and year boundary

Before target disclosure add a descriptive check of what "new" means.
This analysis was specified after the first writing requests began.
It does not select or replace any outcome, admission rule, study
member or writer. All 137 target components enter the main analysis.

The [allocation record](../journal-transfer/IDENTITY.md) gives aggregate
counts of previous journal membership and year ties. Recover two bits per
component in the fixed order 524 through 660. The first is one if a
journal identity component contains a member of either of the two earlier
linkage panel rosters. The second is one if the last year in panel A
equals the first year in panel B. Zero implies a strict year gap.
Membership refers only to those panel rosters. Article and author
exclusions apply throughout.

The [identity procedure](eval_strata.py) reproduces the assignment
under the original projection restrictions. It may not read client
receipts, numerical designs or private openings. Write only binary
flags in roster order and method fingerprints. The decision process has
no use for either flag. No group membership is supplied to a writer,
ranking rule or approval policy.

Report the same point estimates and signs in both partitions and the
intersection of first-seen and strictly separated components. All
writers and controls enter every nonempty subset. Give the actual
size and mark an empty subset unavailable. Reconcile both pairs of
disjoint sums with the full sample. There is no subgroup decision
threshold. Overlap of journals and the calendar density are properties
of the sample. They cannot be interpreted as randomized interventions.
The projection has no publisher identity for a publisher deletion check.
