# Does new feedback improve the choice of trials at fixed capacity?

**The updated rule did not improve sustained selection in this development study.** At the fifth checkpoint it trailed a rule that simply ranked offers by cumulative lead in all six arrangements. The correctly paired calibration data gave a lower average payoff at that checkpoint than the assignment reference in all six. The magnitude and even the direction of change from the first checkpoint depended on the arrangement.

This study uses human judgments of article relevance from [BioCreative VI](https://aclanthology.org/W17-2321/), released in the [NCBI archive](https://github.com/ncbi-nlp/BC6PM). The first screening pilot had increased admissions from 46 to 85 while gaining one additional correct classification. Here the number of admissions at every gate is fixed. This changes the question from how often to switch to which offers to advance. Only the 1,280 previously used development articles and the original fit of 1,200 articles contribute. There are no new agent calls, independent confirmations, or changes to the deployed decision policy.

## Comparison

The [protocol](PLAN.md) defines the split and the update. A [pre-analysis amendment](AMENDMENT.md) retains the original nine forced mismatches and adds all 24 permutations and a common-intercept control. All permutations include the same set of target values. The 24-way average includes the aligned assignment once. It removes the systematic negative association induced by removing all fixed points. The comparison averages **realized payoffs** across assignments.

At each checkpoint a fixed-sized calibration packet supplies a fitted vector b. The learned map sends b to a + B b. The first checkpoint uses a zero intercept and an identity matrix. Each later checkpoint adds a past transition to the regression predicting centered next-window differences in correct counts in the following packet. There are four updates between five observations of one numerical procedure. The test for a contribution from B holds the fitted a fixed and replaces B by the identity.

The two evaluation packets supply 16 blocks with six comparisons per block and 15 payable positions per comparison. Per directed pair, four of eight offers enter trial, two are installed and one is retained. Of 1,440 scheduled positions, 420 use a challenger. Choices at ties are averaged over the eligible paths. Six rotations make each of the other packets the calibration packet once. For each rotation the same packet serves all checkpoints. Values below are mean additional correct classifications per 100 scheduled positions, averaging rotations within fold and then four folds equally. Tests of multiple arrangements reuse the same articles.

| Checkpoint | Gain over incumbents | Aligned minus assignment mean | Gain over a alone | Gain over pooled regression | Gain over cumulative lead |
|---|---:|---:|---:|---:|---:|
| 1 | -0.09056 | +0.07163 | +0.02446 | +0.19457 | -0.00056 |
| 2 | -0.11830 | -0.02549 | -0.11749 | +0.07569 | -0.02830 |
| 3 | -0.18206 | -0.04086 | +0.02415 | -0.04590 | -0.09207 |
| 4 | -0.06925 | +0.08170 | +0.03587 | +0.16061 | +0.02074 |
| 5 | -0.17141 | -0.01685 | -0.05152 | -0.13806 | -0.08142 |

The primary gain changed by -0.09150 in the early period and +0.01065 in the late period. The corresponding pairing changes were -0.11249 and +0.02400. Both first-to-last changes were negative in three folds and positive in the third. The fourth checkpoint was favorable against several controls. It was not the prespecified endpoint.

The overall change in pairing advantage was -0.08849. Comparing to the nine forced mismatches gave -0.06535. Of the 24 individual reference assignments, four gave positive changes, 19 negative and the identity gave zero. These are dependent sensitivity checks. Against a + b at the endpoint the learned transformation added 0.02488 to the aligned payoff, while its contribution to the pairing contrast was -0.00255. A favorable change in the level does not establish better use of correctly linked feedback. Omitting the visible correctness feature reduced the endpoint by 0.07725. The resulting rule still used historical targets to fit its other coefficients.

## Sensitivity to arrangement

The first two columns show checkpoint five minus one. The last three compare policies at checkpoint five. Reverse exchanges candidates and incumbents before fitting and evaluation.

| Order | Change in level | Change in pairing | Pairing | Versus lead | Versus uniform |
|---|---:|---:|---:|---:|---:|
| Hash | -0.08085 | -0.08849 | -0.01685 | -0.08142 | -0.05640 |
| Hash, reverse | -0.02603 | -0.02021 | -0.07109 | -0.13865 | -0.02626 |
| Article key | +0.04181 | -0.06939 | -0.10765 | -0.15964 | +0.01905 |
| Article key, reverse | +0.10988 | -0.01908 | -0.00906 | -0.10505 | +0.14547 |
| Disagreement | +0.18685 | +0.23762 | -0.02684 | -0.03731 | -0.09941 |
| Disagreement, reverse | +0.15732 | +0.18974 | -0.05295 | -0.10940 | -0.11838 |

Grouping by disagreement gave the largest improvement. Even there the paired rule started well below the assignment mean and remained below it at the endpoint. Both directions lost part of their early gain after checkpoint three. An increase relative to a poor starting point can coexist with inferior selection.

Replacing the initial gate policies by their final counterparts in trial, installation and retention order attributed -0.10240, +0.01896 and +0.00258 to those gates on the primary layout. Replacing them in reverse gave +0.00045, -0.05175 and -0.02956 in the same column order. The sums agree before rounding. Each earlier choice changes the set of later offers, so the data do not identify one responsible gate.

## Limits of inference

The [exchangeability argument](EXCHANGEABILITY.md) explains why arbitrary reshuffling can make even a capable learner uninformative about the next set of articles. The actual hash is a deterministic layout. Imposing equal deployment counts also removes potentially useful adaptation of the number admitted. The intervention budget provides a clean targeting check but cannot certify unconstrained acceptance, rejection or rollback. Scores concern document screening. They do not check the truth of an assertion, biological performance or the scientific merit of an autonomous proposal.

All folds share the fitted screeners. Their historical training packets overlap and the different orders reuse observations. We do not treat them as independent draws. The development criterion failed. These summaries cannot justify installing the method or a claim that self-improvement accelerates.

## Reproduction

Use standard-library Python 3.12 or newer. From the repository root add the absolute path to `src` to `PYTHONPATH`. Change directory to `docs/rsi/review-adaptation`. For example, on a POSIX shell run

```sh
export PYTHONPATH="$PWD/src"
python3 -B -m unittest discover -s tests/rsi -p test_review_adaptation.py
cd docs/rsi/review-adaptation
python3 -B -m unittest discover
python3 -B run_review.py check aggregate.json
python3 -B readout.py aggregate.json results
```

[Aggregate data](aggregate.json) include rational fold averages for every assignment and rounded summaries. The offline check recalculates those summaries. The readout independently differences the fold values before averaging, verifies the progression tests, and creates five CSV files in a new directory. Recalculation from the original archive requires a separate command with public network access.

```sh
python3 -B run_review.py compute reproduction
python3 -B readout.py reproduction/review-63988cb286ff.json recomputed-tables
```

The runner verifies the archive and opens only the triage training member. It screens keys and textual completeness before fitting. The remaining 1,600 labels are never used. It logs attempts, stops on mismatches, and retains neither text nor individual predictions. Two local runs agreed on the following SHA-256 values. The summary binds the analysis scripts and plans after line-ending normalization. The CSV manifest binds the summary and all five output tables.

| File | SHA-256 |
|---|---|
| aggregate.json | `63988cb286ff4b316a679b0b3b528cd34bba42e39fea76e0590d9f1522ccca08` |
| results/manifest.json | `1d7a7eaa4a9b49aa3d2e79fb75dc466afa3d09ba2cba9369f1b2785553c7f43f` |
