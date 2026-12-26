# How many subjects could support an external comparison?

The [2017](https://trec.nist.gov/data/precmed2017.html) and [2018](https://trec.nist.gov/data/precmed2018.html) NIST Precision Medicine Scientific Abstracts tasks provide a possible source of article relevance assessments. The organizers describe the [assessment process](https://trec.nist.gov/pubs/trec27/papers/Overview-PM.pdf). We used the [versioned ir_datasets archive](https://github.com/ir-datasets/ir-datasets-mirror/tree/a75ad34834bfd8dae2a2d320e380689face76042) after the [earlier attempt](../../index-transfer/validation.md) to retrieve NIST files failed.

Only the first fields of each assessment row supplied a topic number and a candidate identifier. We did not interpret relevance grades, retrieve clinical trial records, inspect topic text or calculate scores. The first [audit](PROTOCOL.md) used identifiers. A second [audit](ALIASES.md) used normalized title hashes for duplicate detection. Both were exploratory. This source can potentially test transfer to another literature task. Its coverage of protein-specific topics is unknown.

## Exclusions

First exclude identifiers in the cumulative inventory, including the entire raw 2020 and 2021 citation collections. It contained 2,166,786 numeric identifiers and 1,913,869 title hashes. Next exclude every candidate identifier appearing in more than one topic or year. Exclude missing titles, matches to historical title hashes and titles shared by multiple identifiers anywhere in the two new collections. Each removal is counted once in this order.

| Candidate records | 2017 | 2018 |
|---|---:|---:|
| All assessment rows | 22,642 | 22,429 |
| Rows with a canonical numeric identifier | 21,220 | 20,166 |
| Removed by historical ID | 4,910 | 4,289 |
| Removed by shared ID | 5,903 | 6,512 |
| Missing usable title after ID exclusions | 13 | 6 |
| Historical title match | 104 | 186 |
| Other nonunique title | 80 | 270 |
| Remaining | 10,210 | 8,903 |
| Topics supplying at least 180 papers | 28 of 30 | 27 of 50 |
| Topics supplying at least 300 papers | 18 of 30 | 9 of 50 |

The 30,596 distinct numeric identifiers included 1,896 shared across years. All 31 metadata requests succeeded. They yielded 30,569 title hashes, with 239 duplicated titles across 911 identifiers. We could not recover titles for 27 identifiers, including eight that were already excluded. Some historical records also lack titles. Unavailable titles, aliases, and errors in mapping an archived number to a publication limit the check.

The [identifier census](roster.json) and [title census](aliases.json) give the complete counts. At 180 papers per topic the two years could provide 5,040 and 4,860 distinct positions. The corresponding counts with 300 per topic are 5,400 and 2,700. More papers within one topic cannot replace independent topics.

## Related topics

We measured the overlap of the original sets of numeric identifiers before selecting individual articles. Connect two topics when the intersection contains at least one fifth of the smaller set. Across the 80 topics there were 49 connected components, the largest containing 18 topics. Twelve pairs connected the years. The maximum number of cross-year pairs sharing no topic was five. A separate title-based check gave the same number. With a one-tenth threshold there were only 20 components in the full graph, the largest containing 51 topics.

Restricting the graph to the 55 topics with at least 180 eligible records leaves 45 components at one fifth and 26 at one tenth. Restricting first can break chains linking two eligible topics through an excluded topic. Retain the full graph when allocating development and evaluation topics. These cutoffs describe sensitivity to related candidate pools. They do not estimate semantic independence or the number of independent errors. The [graph statistics](topics.json) include the matching and title checks.

**No new relevance outcome has been evaluated.** None of these counts tells us how many positive judgments remain after removing shared articles. The [historical decision diagnostic](../README.md) also failed its feasibility criterion. The assessment remains closed. No raw title, identifier list, relevance assignment or clinical record is distributed here.

## Sensitivity of a future paired comparison

In a post hoc [planning calculation](planning.json), we assigned connected components using all 80 topics before applying the eligibility filter. At overlaps of 20% and 10% the 55 eligible topics occupy 44 and 20 components respectively. The largest linked component contains four eligible topics at 20% and 28 at 10%. This difference matters when each topic contributes equal weight.

Suppose the paired differences have common variance, correlation ρ within each component and zero correlation otherwise. For component counts m and total N, the effective size in this model is N² divided by the sum of m[1+(m−1)ρ]. For a single two-sided comparison at 0.05 with 80% power, a normal approximation gives a detectable mean difference of approximately 2.802 divided by the square root of effective size, in units of the standard deviation of paired differences.

| Assumed correlation | No links | 20% overlap graph | 10% overlap graph |
|---|---:|---:|---:|
| 0 | 0.378 | 0.378 | 0.378 |
| 0.5 | 0.378 | 0.423 | 1.073 |
| 1 | 0.378 | 0.464 | 1.470 |

These scenarios illustrate sensitivity to clustering. They are not estimates of observed correlations or power. The normal approximation is particularly uncertain with few components. Multiple comparisons, shared path effects and limited action support could further reduce sensitivity. Run [planning.py](planning.py) in the same private copy after the second stage to reproduce them.

## Reproduction

The archived scripts read or create private projections in their own directory. Network collectors refuse to run in this documentation directory. To repeat the availability audit copy only the Python sources to a new private working directory outside the repository. Add the repository root to the Python module search path. The complete exclusion replay requires the same private caches and sibling directory layout as the [lineage acquisition](../../lineage-study/acquisition/PROTOCOL.md).

Run `inventory.py` to regenerate the identifier projections from the pinned public archive. Then run `audit.py` against the earlier history. The optional second stage uses `title_keys.py --hashes` to request public metadata, `aliases.py` to check all receipts and tally exclusions, and `check_topics.py` for overlap statistics. The only data preserved locally from the public metadata responses are identifiers and normalized title hashes. A live metadata service may change. Compare every projection digest before claiming an exact replay. The original [archive requests](events.jsonl) and [metadata receipts](metadata.jsonl) are preserved.

The public checks run from the repository root using the existing Python environment with the repository root on the module search path.

~~~sh
python -B docs/rsi/decision-signal/availability/checks.py
~~~

These checks cover exclusions on synthetic inputs and internal consistency of the archived totals. They cannot recreate private inventories from aggregates.
