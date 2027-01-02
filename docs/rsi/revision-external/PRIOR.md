# Identity and allocation for two new subject feeds

Use [the dated allocation](../revision-transfer/PRIOR.md) exactly, with
the fields specified in [the sampling plan](SAMPLING.md). The matching
library and teaching waves now use immunology. The transfer field is
plant biology. The deterministic order retains the `alert36` prefix.
Study names and numerical labels in that ordering do not identify
reused observations.

The [history manifest](history.json) contains the same 24 inventories
and a 25th covering **all 33,157** works encountered in the preceding
intake. Its [closing record](../revision-transfer/interruption.json)
gives the digests of the query and of 289,468 distinct aliases. These
include unused, excluded and reserved works. Compute the alias digest
over distinct keys sorted as ASCII strings, one per line with a final
line feed. The only input from the previous intake is its identity
inventory. Exclude whole connected components with any historical
match, multiple candidates or a within-page repetition. Stop on a
cross-page repetition or conflicting projection. Require both a direct
traversal and a union-based reconstruction.

Use the first two thirds, rounded down, for fitting and the remainder
for the example library. Take up to 64 papers in each teaching wave.
In each field and month, use at most 16 targets and at most half the
available candidates, rounded down. Keep short final groups. Allocate
four earlier observations on distinct days to each group. Do not reuse
these observations across groups. Require at least 60 fitting papers,
30 library papers, 40 per teaching wave and, within each field, 230
targets in at least 24 months and 60 groups. Missing support or any
shortfall ends the experiment. Check the allocation without accessing
the target labels and apply the unchanged [admission tests](../revision-transfer/ADMISSION.md).
