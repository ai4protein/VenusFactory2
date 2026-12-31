# Which comparisons could change the ranking?

Two implementations reconstructed the same [decision histories](review.lock) before target annotations were available. Twelve writing blocks each supplied decisions for 226 pairs. Each of these 2,712 cases included 189 paths with five turns. The [first article](support.lock) in each pair supplied observations. All comparisons below use numerical features alone for the second article.

None of the 153 [valid offers](offer_counts.csv) repeated an earlier ranking formula or complete reviewer in the same history (0%). Distinct expressions can yield the same action. Three missing first drafts supplied no offer. The shared first draft counts once per writing block.

## Stability relative to the shared first generation

The [agreement table](early_agreement.csv) compares each rule with G1 on each of the same three offer sequences. Transfer means a decision about who will review the next offer following turns one to four. The three action columns concern ranking decisions on turns two to five. Each percentage gives the share of actions unchanged. Agreement on a single action can occur even if the preceding choices led to different alternatives. Each percentage uses 15,552 comparisons for ProGene and DrugProt or 16,992 for GENIA. These descriptive percentages weight every decision equally. The primary effects weight journals equally.

| Assessment | Feedback | Revision | Transfer | Action under revised succession rule | Action with history | Action without history |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| ProGene and DrugProt | Paired | G2 | 97.48% | 96.59% | 86.66% | 87.01% |
| ProGene and DrugProt | Paired | G3 | 50.34% | 74.45% | 87.12% | 88.25% |
| ProGene and DrugProt | Paired | G4 | 64.05% | 82.87% | 87.95% | 88.58% |
| ProGene and DrugProt | Paired | G5 | 35.38% | 69.66% | 87.29% | 87.97% |
| ProGene and DrugProt | Displaced | G5 | 53.23% | 69.36% | 82.65% | 86.21% |
| ProGene and DrugProt | Withheld | G5 | 96.90% | 95.17% | 87.28% | 87.69% |
| GENIA | Paired | G2 | 97.52% | 96.69% | 86.43% | 87.18% |
| GENIA | Paired | G3 | 51.55% | 74.75% | 86.95% | 88.52% |
| GENIA | Paired | G4 | 64.27% | 82.67% | 87.33% | 88.72% |
| GENIA | Paired | G5 | 36.20% | 70.11% | 86.91% | 88.17% |
| GENIA | Displaced | G5 | 53.59% | 69.79% | 82.47% | 86.25% |
| GENIA | Withheld | G5 | 96.47% | 94.76% | 86.83% | 87.86% |

## Limits before seeing the answers

The [maximum possible change](article_bounds.csv) assumes one common set of binary annotations for each article across all writers, menus and decisions. The table gives the absolute limit for each comparison separately in percentage points. The first three compare G5 with G1. The last compares G5 with G0. Each requires a gain of 0.5 percentage points. A limit above the threshold does not establish that such a gain is likely, or that several changes can be attained simultaneously.

| Assessment | Succession, S | Fixed reviewer, F | Contribution of history, L | Active ranking, N |
| --- | ---: | ---: | ---: | ---: |
| ProGene and DrugProt | 10.3936 | 2.5819 | 0.3305 | 4.4825 |
| GENIA | 9.5517 | 2.5971 | 0.3404 | 5.9861 |

Neither assessment could reach the required change in L on the observed choices. Comparing lists separately gave limits of 8.0715 and 7.8098 percentage points. Using the same binary labels for all lists from one writer reduced these to 0.6416 and 0.5928. Requiring the same labels across writers reduced both below 0.5. Only 31 of 108 pairs and 53 of 118 retained any nonzero coefficient for the change in L. The remaining pairs cannot contribute to this change even if they contain many annotated words.

In the paired arm, disabling the return of **review authority** changed none of the 2,712 final rankings. Its [effect on terminal precision](list_changes.csv) must therefore be zero in each assessment and each author sensitivity. Disabling return to an **earlier ranking** changed 18 final lists in each collection. The two types of reversal have different consequences.

These restrictions preclude a positive decision on the use of history, sustained gain and the entire set of active controls. They leave open the direction and size of the realized changes and the outcome of the succession comparisons. All original assignments, tests and criteria remain in force. See [the derivation](SUPPORT.md), [the planned analysis](ANALYSIS.md) and [the diagnostic of successive revisions](REVISION_STEPS.md).

## Independent numerical check

For a completed study, run `python -B -S verify_steps.py RESULTS` here with the SHA-256 of `results.lock` in place of RESULTS. The [public reader](verify_steps.py) uses Python's standard library. It checks the limits for both the main and author-restricted estimates and reconstructs all adjacent changes from integer contributions. The [illustrative cases](test_verify_steps.py) include a wrong denominator, a missing component, an out-of-range estimate and disagreement with a trajectory.

The first negative test set the count of an empty synthetic group to zero. Since this left the record unchanged, the expected rejection did not occur. The revised test increments the count and requires the record to differ. All three tests then passed. The logs have SHA-256 values `1b274c198958dbfec32f9c267e0bdba48ea8953d392c704b060f174d5887fadb` and `1002d02edd0730c1586ac8e44def4914501e0c6f93f5e81a5eeead78f8150ec3` respectively.
