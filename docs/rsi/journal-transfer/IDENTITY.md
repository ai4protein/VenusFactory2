# Article exclusion and journal assignment

Before any ranking, verify each declared acquisition receipt and
projection. Number the first 84 parts from 0 through 2,519,999 in
study order, followed by the next 165 parts from 2,520,000 through
7,469,999. These internal offsets allow custodians to check disjointness
without publishing article titles, subject terms, names or links.

## Identity checks

Rebuild the journal graph from all available journal identifiers,
serial numbers and title aliases, with the earlier inventory and
calendar coverage. Include ineligible source rows. Recover the
author signatures from both complete prior rosters using their
disjoint offset ranges. Require the declared individual signature
counts, distinctness within and between rosters, and no selected
article in the current roster.

Among the projected records, classify exclusions in the following
order to avoid double counting.

1. Multiple available PMC or DOI aliases.
2. A previously assigned article, even if it was never queried.
3. A match to an earlier citation author signature.
4. A match to either prior linkage roster's author signatures.
5. Earlier citation or calendar pilot alias overlap.
6. Repetition of an identity anywhere in the two complete frames.
7. Earlier inventory match, including the legacy probe set.

Check both title forms, MED, available PMC and DOI keys for repetitions,
on both sides of a duplicate. Count author matches separately before
this partition. The catchment includes the papers of the previous
sampling frames, so requiring absence from the two frames themselves
would remove all candidates. Require absence from both allocations.
The [sample rationale](SAMPLE.md) records how the count pilot informed
the calendar boundary.

## Deterministic assignment

Reuse the fixed [allocation algorithm](../linkage-scale/scale_roles.py)
and [article order](../heading-link/heading_roles.py). Start with
exclusive components and then allocate shared ones according to
relative progress toward the early and late minima. Do not reserve
authors on a failed attempt. Use the first 24 nonconflicting articles
in the declared order for a selected journal component. Sort them by
year with deterministic tie breaking, then permute the two sets of
twelve separately. The A and B panels can share a boundary year.

| Positions, zero based | Use | Components |
|---|---|---:|
| 0 to 19 | Conventional fit | 20 |
| 20 to 403 | First four teaching and assessment waves | 384 |
| 404 to 499 | Reserved fifth wave | 96 |
| 500 to 523 | Later adaptation | 24 |
| 524 to 660 | Terminal comparisons | 137 |

For each band record its calendar limits, ties and the number of
components with any overlap with either older panel roster. Do not
supply these flags to the rankers, policies or writers. Require all
661 components, distinct article offsets and author signatures,
7,470,000 accounted input rows and exact agreement with the
[feasibility counts](feasibility.json). Reproduce the complete
allocation from the authenticated projections during independent
matrix verification. Only then can the first 404 components supply
labels for fitting and eligibility checks.
