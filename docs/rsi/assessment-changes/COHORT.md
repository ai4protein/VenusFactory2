# Constructing the time split

## Entry to the study

Start with the [earlier file enumeration](../action-credit/PEER_INVENTORY.md) and verify its 41,951 XML paths. Among 3,898 identifiers with the first two Reviewed Preprints, set aside 12 pairs for format inspection before counting eligible records. For that sample order the identifiers numerically, take four consecutive bins at floor quartiles, and in each take the three smallest SHA-256 values of the ASCII string `vf2-evidence-format-32a/` followed by the unpadded decimal identifier. Break any tie by numerical identifier.

Count the word protein or proteins in the initial title or primary abstract, using Unicode compatibility normalization, case folding and alphanumeric tokens. Do not use translated titles, teaser abstracts or a revised title to assign topics. The two cohorts are nested. For the main cohort at least one of the two fields must match. The title-only subset is too small for a separate comparison.

| Requirement, in order | Title only | Title or abstract |
| --- | ---: | ---: |
| Topic in the first version (3,886 screened) | 209 | 1,054 |
| Two research articles with matching identifiers and an eligible licence | 209 | 1,053 |
| A title and default abstract on both, with coherent dates and one editor report | 203 | 1,030 |
| A single recognized strength term per version | 173 | 884 |
| No detected previous contact on either version | 25 | 650 |

For each version require its numeric publisher identifier, canonical DOI and corresponding version DOI. Accept a single CC BY or CC0 link. Require the same original date on both versions and the same prior reviewed-preprint date in version two, with its update strictly later. Use only the editor report's structured evidence-strength keyword group. For the broader screen, 151 pairs failed the unique term requirement, including five that had failed another requirement. The incremental loss is 146.

Title aliases differed between versions in 161 of the 884 pairs. Compare title aliases and canonical and version-specific DOIs from both versions with the previous 20 bibliographic inventories and the titles available through [SciFact](https://github.com/allenai/scifact). These include screened candidates. In the broader cohort 176 matched on titles, 212 on DOIs and 154 on both. The union was 234. One of these was detectable only from version two. No manuscripts shared a title alias with another in the 884 pairs. Prior contact is a conservative exclusion. It does not indicate which articles were used by a model. Name matches and research group membership are not part of this screen. A nonmatch cannot establish independence from all earlier work.

## The two publication dates

Let the first and second public dates be a and b. In the 650 eligible pairs the empirical quartiles of b minus a were 98, 161 and 237 days. Use the order statistics with ranks rounded up. There were 411 distinct first dates and 430 distinct second dates. Respect ties even if they change the number of records in a wave.

| Intended cumulative number of completed manuscripts | Actual | Already started, still pending | Strictly later starts |
| ---: | ---: | ---: | ---: |
| 120 | 120 | 116 | 414 |
| 160 | 160 | 124 | 366 |
| 200 | 201 | 143 | 306 |
| 240 | 241 | 142 | 267 |
| 280 | 280 | 131 | 239 |

All boundaries use the second date at the specified rank, starting at one. Assign the entire day to the earlier portion. Do not move subsequent target ranks. Use completions through rank 80 with ties for fitting (82), then through 120 for a development library (38 on 22 dates). The four sets of teaching targets have 40, 41, 40 and 39 manuscripts. These are historical exercises at the time of writing. The development library preceded their completion dates, but their first versions could already have been public.

Let c be the day of completion 280. The 370 later completions are not 370 fresh papers. The 131 manuscripts with a ≤ c < b form a separate observation library. Only assessments with b strictly earlier than a new target's first publication may be used. The 239 manuscripts with a > c cannot supply observations to any other target. Having four earlier observations permitted 232 targets. Requiring four distinct days permitted 230. Retain the other nine in the accounting. These 230 targets span 165 initial publication dates in 22 months. At eight and sixteen distinct earlier days the counts would have been 222 and 197. The primary requirement is four, fixed before these counts.

The time screen required 64 fitting examples, 32 prior examples on 16 days, 32 articles in each teaching wave and 160 later targets covering 100 first-publication days in 12 months. These are feasibility checks. The population has a single publisher. It cannot reproduce the multiple-journal sampling design in the [original study](../evidence-availability/ALLOCATION.md).

## Source access

The independent field projections compare only structural eligibility before allocation. Article data, identities, editorial text, names and exact publication dates remain outside this repository. Anonymous receipts cover source acquisition and date eligibility. Rechecking previous contacts requires the earlier identity inventories. The preliminary public path enumeration by itself cannot support a reconstruction of the historical exclusions.

An initial time audit stopped because the path module was imported inside a function after its first use. The run stopped before reading article records. The corrected run used the same inclusion mask rule, source hashes and timing boundaries. Earlier connection and directory checks are recorded separately from missing or invalid articles. The checks were recorded locally and have no external preregistration timestamp.
