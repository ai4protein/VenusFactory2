# Why changing more decisions did not resolve the loss

This is a diagnostic of the previously used calibration sample. The [independent assessments](../feedback-operator/results.md) remain unchanged. No unseen publications, new proposals, or extra token allocations were used. The analyses are exploratory. An independent reader had computed several counts from the calibration sample before this implementation was run.

## What changed at the fifth generation?

Each calibration set contains 720 offers. Each prediction comes from a fit that excluded the offer's entire parent path and its entire document triple. The 120 folds each contain 594 training cases and six assessments. Positive values denote savings in percentage points per period relative to the original, uncorrected decision. The [design](DESIGN.md) specifies timing and controls. The prior comparator weights historical performance by 20, and follows the original continuation rule for newly permitted trials.

| Rule | Topics | Evidence codes |
| --- | ---: | ---: |
| Retained G5 | 0.000434 | −0.003385 |
| Minimum support reduced to one | 0.000434 | −0.003212 |
| Required benefit reduced to zero | 0.003342 | −0.013281 |
| Both changes | 0.003429 | −0.013889 |
| Displaced outcomes with original cutoff | 0.000000 | −0.001823 |
| Displaced outcomes with zero cutoff | −0.002257 | −0.004253 |
| Historical performance given fixed weight | 0.005035 | 0.001563 |
| Mean within the original branch | 0.002691 | −0.012500 |
| Shrunk mean by sign of past performance | 0.003646 | −0.012630 |

The original rule changed 11 refusals on one topic path and 47 on two evidence-code paths. Neither lowering the sample requirement nor changing the generation activated the acceptance and withdrawal corrections under the original cutoffs. On both collections, a constant positive training benefit of 100 basis points with a zero cutoff elicited a switch in every supported case, 716 of 720 and 711 of 720. This artificial control checks that the three routes to changing a decision are executable.

## Did the additional changes identify better opportunities?

Below, sums are unnormalized basis points over both periods. Divide by 144,000 for the contribution to the full-sample mean in the first table. Excess is the observed sum minus the expected sum from switching the same number of cases drawn uniformly from that initial branch. The latter calculation is descriptive and uses calibration outcomes.

| Original decision with zero cutoff at G5 | Changes / total | Paths with changes | Sum | Excess |
| --- | ---: | ---: | ---: | ---: |
| Topics, refusal | 62 / 505 | 4 | 237.50 | 465.40 |
| Topics, acceptance | 94 / 150 | 12 | −318.75 | −299.17 |
| Topics, withdrawal | 61 / 65 | 11 | 562.50 | 46.35 |
| Evidence codes, refusal | 188 / 421 | 11 | −1,287.50 | −1,161.91 |
| Evidence codes, acceptance | 104 / 224 | 12 | −825.00 | −708.93 |
| Evidence codes, withdrawal | 57 / 75 | 11 | 200.00 | −9.00 |

Reducing the cutoff exposed the cost of reversing prior acceptances. For these cases, withdrawing reduced the return in both collections, even relative to a random change at the same frequency. Continuing after an initial withdrawal yielded a positive total in each collection, but the sum on evidence codes fell slightly below the random expectation. The strongest change in direction across collections occurred when admitting previously refused trials. These comparisons give no basis for a global decrease in the threshold.

## How stable were the observed returns?

The same 30 calibration columns were regrouped into six sets of five. Each set supplied one initial observation and two pairs of later observations. Each offer has two returns for a switch with the same initial information. For a review, both returns use the same trial evidence and different final outcomes.

| Collection and original decision | Same nonzero sign | Opposite signs | Either zero |
| --- | ---: | ---: | ---: |
| Topics, refusal | 87 | 73 | 138 |
| Topics, acceptance | 42 | 34 | 19 |
| Topics, withdrawal | 4 | 13 | 22 |
| Evidence codes, refusal | 91 | 65 | 74 |
| Evidence codes, acceptance | 48 | 46 | 51 |
| Evidence codes, withdrawal | 21 | 22 | 14 |

Different blocks of publications often imply different directions for the decision. Only four of 39 topic withdrawals gave the same nonzero sign. Reuse of offers and changes in document composition preclude an interpretation as irreducible random error. For the original G5 rule, too few paths changed to obtain a positive lower bound using the earlier four-standard-error criterion in either collection. None of the controls in the first table has a strictly positive lower bound on both. A future evaluation would need decision-relevant information that predicts signed gains across blocks and an independent test of whether later changes to the procedure improve those predictions.

## Verification

[The input](slice.json) contains only the designated columns, packets and retained specifications. [The output](report.json) contains 54 evaluations per collection including all generations, the artificial controls, squared errors, changes by original action, deletion ranges and the structural limits. An independent calculation agreed on the original and zero-cutoff actions and savings by branch and generation, and on all repeated sign counts. There was no independent rerun of the original language model calls.

From this directory use Python 3.12 or 3.14. No third-party packages are required.

```sh
python -E -B -S -X utf8 verify.py
python -E -B -S -X utf8 check.py slice.json
```

The first command checks input and output digests, fold isolation, decision timing, support, ties, independent count fixtures and the uncertainty bound. The second prints the full numerical report. In the full repository, `python -E -B -S -X utf8 extract.py comparison.json` projects the earlier files to a new path. The expected SHA-256 of this projection is `06ecc0db5d1fe81e76f59df156553d1761cc1a80084d2130f5b8edb9b80132b7`. The analysis runs without access to the omitted groups.
