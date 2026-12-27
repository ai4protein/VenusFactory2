# Can review decisions support an independent test of policy changes?

**The study stopped before scoring.** The final 78 eligible review families formed 57 independent components. The planned pilot required 70. No estimate of policy learning or its absence follows from these data.

A review question changes what a reader should retrieve. An article may be suitable for one review and unsuitable for another. Repeated use of that article can also make two apparently different reviews dependent. We studied whether a public collection could support a comparison of successive decision methods without reusing publications between stages.

## Target and sample

[Chan and colleagues](https://doi.org/10.1017/rsm.2025.1) distinguish studies listed as included, studies listed as excluded and additional references in systematic reviews. We considered only the first two categories for a potential ranking task. An additional reference has no explicit negative judgment for our purpose. The eligible set would describe decisions conditional on a listing, not the full initial screening population. Review decisions cannot establish clinical effects or performance in protein design.

We used the main archive of [Title and Abstract Screening Data for Systematic Review, version 1](https://doi.org/10.17632/7sgmg89zb6.1), by Gary Chan, Estrid He, Janni Leung and Karin Verspoor, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The analysis computed aggregate counts and links, without redistributing the underlying records. The separate simulation archive was not accessed. The source contains 544,157 rows. Of these, 3,450 did not yield an unambiguous CD review-family number under the specified rule. A search against all 90 previous CLEF family numbers found 87. We excluded both groups.

The [title vocabulary](CAPACITY.md) includes 28 terms for proteins, their classes and selected names. It describes the review title, not the content of every paper. We found 177 matching review families. Just 29 contained the exact word protein or proteins. A family needed ten distinct normalized candidate titles, each containing five or more words and at least 30 characters. We joined families with the same normalized review title or a shared candidate title. A chain of these connections forms one allocation unit.

| Sequential screen | Families | Exact protein wording | Distinct family and title pairs | Families sharing candidate titles | Components | Largest component |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All references | 176 | 29 | 11,373 | 166 | 13 | 161 |
| Explicit study lists only | 131 | 21 | 5,764 | 66 | 84 | 21 |
| After historical title exclusions | 118 | 16 | 4,895 | 49 | 84 | 16 |
| Exact bibliographic matching | 84 | 8 | 2,957 | 37 | 58 | 16 |
| After quarantining batches with missing terms | 78 | 8 | 2,575 | 30 | 57 | 11 |
| Independent identity check | 78 | 8 | 2,575 | 30 | 57 | 11 |

Removing papers can break connections or remove entire reviews. This explains why the number of independent groups can rise even as fewer papers remain. Shared papers must stay in a single allocation unit. Counting repeated proposals or random seeds as additional review groups would overstate precision.

## Two feasibility questions

The same-publication comparison stopped after the historical title check. Only 49 families still shared any candidate titles. Each independent group contributing a comparison needs at least two such families. Even the optimistic bound of 24 groups falls below the minimum of 30. This bound relies on retaining a one-to-one mapping between normalized titles and publication identifiers. The first 84 groups after historical title exclusions included only 15 groups with shared candidate titles.

The primary study required 40 components for five generations with two independent components for each of four stages. The stages were initial appraisal, trial, monitoring after installation and follow-up. At least 30 further components were required for the paired comparison of frozen decisions. The [precision analysis](PRECISION.md) explains why reaching the minimum of 70 would still leave uncertainty about power.

## Verification of article identity

The five [headers](columns.json) supply neither PMID nor DOI. A unique normalized title match against a complete PubMed result set was therefore a necessary identification step. The [title check](title_counts.json) incorporated 2,490,140 available title signatures, including the earlier 1980s sample, without querying previous performance. We also resolved 115 distinct publication DOIs for 119 previous reviews through [Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/). Their 115 title signatures and 165 DOI signatures including related identifiers did not match the first projection. These exclusions cannot resolve unrecorded aliases, translated titles or conceptual overlap.

We sought 4,659 distinct title matches. The [first inventory](id_inventory.json) contains 391 initial search groups and 16 binary splits. Four single-title searches still exceeded the 180-record limit. They contributed no matches. A total of 7,219 identifiers appeared in the responses, including 460 that did not occur in complete terminal searches. We retained those 460 in the exposure inventory. All 6,759 terminal identifiers were verified against the requested lists. The [additional checks](RECHECK.md) identified 572 candidate titles in 48 terminal batches with at least one missing search term. We quarantined all titles from these batches. Before the minimum family size was applied, 2,661 candidate titles remained eligible. After that minimum the pool contained 2,444 distinct publications, 417 without a DOI. These figures refer to the first strict projection.

The table is descriptive. Study-list membership was used only to eliminate additional references. A global histogram verified the three published source totals. The screening analyses did not use the direction of an individual decision, generate a candidate strategy or evaluate any program. The locks were local. The [additional identity audit](RECHECK.md) was specified after observing incomplete coverage in the retrieval log.

## Final decision

The [second pass](identity_recheck.json) repeated 353 terminal searches covering the provisional matches and checked publication metadata in 41 batches. The returned search identifier sets were unchanged. The common projections agreed between passes. We screened additional version attributes and incoming bibliographic links, distinguishing these from the presence of any outgoing correction or comment in the original projection. Including 1,533 linked identifiers brought the union for future exclusion to 8,430 identifiers. Some links referred to papers already in the supplied sets.

The final screen left 57 components. The shortfall was 13, even though 78 individual review families met the per-family minimum. We did not partition these groups, inspect directional performance, reuse cases across stages or change the minimum. This decision leaves the [earlier result on development data](../learner-revision/OPERATOR_RESULTS.md) without a new independent test.

[Verification instructions](REPLAY.md) describe the public reconstruction, the archived scripts and the [request records](retrieval.json). The [initial scope](SCOPE.md), [capacity criteria](CAPACITY.md), [list union](UNION.md), [past review check](PAST_REVIEWS.md), [identity plan](IDENTITY.md) and [mixed response handling](BOOK.md) distinguish the different decisions made during assembly.
