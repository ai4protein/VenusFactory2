# Can a single human screening decision provide an independent test?

The G category of the [TREC 2005 categorization task](https://dmice.ohsu.edu/trec-gen/2005protocol.html) records which papers were sent for further curation. The journals are JBC, JCB and PNAS. The [initial inventory](mgi-screening-validation/README.md) concerns PMID overlap only. The [second audit](mgi-screening-validation/title_guide.md) adds normalized titles to the exclusions. Only aggregate availability was checked. No model was evaluated against this outcome.

| Year | Original papers | After PMID exclusion | After title exclusion | Sent for curation | Remaining papers |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2002 | 5,837 | 3,867 | 3,866 | 288 | 3,578 |
| 2003 | 6,043 | 4,259 | 4,257 | 352 | 3,905 |

The three extra exclusions matched titles in an earlier retrieval inventory. Earlier corpora without usable titles leave some aliases untested. An absent label means no recorded referral within the official crosswalk. There are no judgments for records outside the crosswalk. The [public inventory](mgi-screening-validation/public_manifest.json) lists the archived audit inputs and outputs. Source-level replay requires the original private caches and the sibling checkout layout. The archived scripts preserve their original relative paths for that replay.

## Planning calculation

Consider a comparison with three consecutive disjoint blocks. The first informs trial admission and the last two measure the value of provisional and continued use. At a reading budget of one in ten, even the 4,257-paper year supplies about 284 scored reading positions per policy under balanced blocks. Reusing the papers on additional paths does not multiply the document count.

A [synthetic example](planning/feasibility.py) uses 3,800 records, three balanced journals and 8% positive labels. It explores block lengths, granularity, ties and power for a difference of one additional referral per 100 reading positions. For four two-sided comparisons at family level 0.05 and a hypothetical paired disagreement rate of 5%, the exact sign-test calculation with 252 scored positions gives approximately 1.7% power. Its approximate planning requirement for 80% power is 5,573 paired positions. These values describe an illustrative independent-pairs model. Actual ranks, labels, disagreements and clustering can differ. The [full scenarios](planning/synthetic_report.json) include other assumptions.

Run `python -E -B -S planning/feasibility.py` from this directory to reproduce the calculation. The simulation reads no article data. Neither its assumed disagreement rate nor the one-point planning target changes the thresholds of the citation study.

## Consequence for design

A single referral task could expose a failure under a different label. Treat it as exploratory until a design with sufficient independent information is available. A stronger test would fix a parent supervisor, candidate changes and decision opportunities across branches. Compare aligned outcomes with outcomes permuted within one action at a time and with a branch permuting all three. Preserve the observable context and the distribution of consequences, and remove any other route to their original pairing. Compare net value including the cost of each trial. Estimate the advantage of learning from a common start at early and late checkpoints. The effect of alignment within one action is conditional on the other two channels. It cannot be summed with their effects to obtain the overall benefit.

## A separate source with multiple curation labels

A subsequent [UPCLASS inventory](upclass-feasibility-validation/README.md) examined identifiers and category assignments only. Of 201,358 unique publication identifiers, 158,114 survived the earlier identifier exclusions including the entire MGI roster. Of these, 155,127 had at least one specific topic after reconciling two spellings of the unclassified marker. The remaining ten topics share publications. The archived label file does not specify the authors' original development and test partitions. Multiple annotations for a single publication, title aliases and missing judgments require separate checks before using this source. No ranking scores were computed for this inventory.
