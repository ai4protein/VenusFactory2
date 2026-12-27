# Revising a procedure before fitting it on different journals

The [five-generation experiment](OPERATOR_RESULTS.md) asked whether a later program could make better revisions and choose better successors. Only one program was replaced after the first round of installations. The [paired tables](TABLES.md), [replay instructions](REPLAY.md) and [execution record](TEST_LOG.md) cover proposal quality, decisions and failed attempts. Two [new sample inventories](ERA_RESULTS.md) fell short before outcome scoring.

## Initial calibration study

Can a change learned from three journals improve the way a procedure learns from the next three? We studied this question using [previously inspected summaries](../venue-editor/DESIGN.md) of papers about proteins. The task was to estimate which assigned subject headings were prominent. The [protocol](PROTOCOL.md) tests support for future comparisons. It does not evaluate a language model or use a new assessment sample.

We fitted a common calibration procedure on 60 journals. In each of 50 disjoint groups, another three journals supplied evidence to revise its coefficients. We froze the coefficients before fitting the resulting procedure separately on the first 12 papers of each block from three other journals. For each target journal, preliminary data determined whether to try the revised procedure, trial observations informed retention and a final audit measured transfer. Each journal received one vote. The two predictors share all 610 blocks of 24 papers.

## Opportunity and performance

Each row below covers 150 target journals. Counts of actions are followed by the mean change in final Brier score if the revision was always used, the mean gain when decisions were enforced, and the best gain possible if all outcomes were known. One basis point represents 0.0001 less squared probability error. Values are relative to the original learning procedure fitted on the same target feedback.

| Predictor | Refuse | Withdraw | Retain | Forced final gain | Realized gain | Hindsight bound |
|---|---:|---:|---:|---:|---:|---:|
| Heading adjusted | 73 | 19 | 58 | -3.966 | -0.538 | 3.057 |
| Title model | 80 | 14 | 56 | -1.432 | 0.126 | 3.466 |

The default source revision reduced final performance for both predictors. The adjusted predictor's realized change remained negative when any one group was removed, ranging from -0.961 to -0.327. The small positive change for the title model could reverse, with a range from -0.100 to 0.375. The [paired results](refits.json) also give the two other source penalties and the local, pooled, unchanged and uncorrected controls.

For each action the table gives the number of groups containing at least one positive and at least one negative final comparison, counted separately. Groups can appear in several cells.

| Predictor | Refuse + | Refuse - | Withdraw + | Withdraw - | Retain + | Retain - |
|---|---:|---:|---:|---:|---:|---:|
| Heading adjusted | 20 | 34 | 10 | 7 | 18 | 26 |
| Title model | 27 | 34 | 5 | 8 | 21 | 22 |

All groups produced three different first-block correction vectors under the same revised coefficients. Every set of ten groups contained both signs of trial and final value for each predictor. This meets the specified support test for individual journal decisions. In a sensitivity check, pooling the three journals before voting left only one and two groups with premature withdrawal, respectively. The title model's realized gain then became -0.095. Such a pooled decision would fail the support check.

## What reassignment changes

With the same averaging scheme, pairing source feedback with its own journal gave higher realized gains than either reassignment. For the adjusted predictor the differences were +1.274 and +0.652 points. For the title model they were +2.175 and +0.328. The smaller title contrast changed sign after omitting one group.

Reassigning target feedback changed the performance of **both** the original and the revised procedure. The following diagnostic compares them with an unchanged external reference, the underlying predictor without any calibration. The first column is the gain of the original procedure. The next column is the additional gain after the trial and retention decisions. Their sum is the resulting gain over the uncalibrated predictor.

| Predictor and pairing | Original procedure | Increment | Result |
|---|---:|---:|---:|
| Adjusted, matched blocks | 7.873 | -0.538 | 7.335 |
| Adjusted, within journal product | 7.898 | 0.002 | 7.900 |
| Adjusted, first shift | -4.775 | 1.709 | -3.066 |
| Adjusted, second shift | -5.050 | 2.246 | -2.803 |
| Title, matched blocks | 10.453 | 0.126 | 10.580 |
| Title, within journal product | 11.146 | 0.257 | 11.402 |
| Title, first shift | -7.519 | 0.974 | -6.545 |
| Title, second shift | -11.310 | 3.125 | -8.185 |

Every shifted target condition had a positive increment but performed worse than the uncalibrated predictor. These results motivate comparing absolute performance and the benefit of adaptation on the same starting point. They cannot establish improved learning across generations.

## Replay

From this directory run `python -B -S verify.py`. This reads the original anonymous coefficients and rebuilds the numerical report. An [independent implementation](independent.py) checks each of the 300 primary decisions and the means of 11 controls per predictor. The original quarter-local corrections and exact rational implementation agreed on all development blocks. This check uses only the Python standard library. It reads no assessment panels or private data and makes no network or model calls.
