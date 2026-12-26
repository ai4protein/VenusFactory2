# Does trial evidence improve the choice between two existing procedures?

**The learned rule failed the criterion for moving to a new experiment.** It reduced average loss relative to using development scores alone. Retaining every proposal performed at least as well in one year and almost as well in the other. Correctly linking earlier evidence and outcomes did not consistently improve decisions.

This exploratory analysis reuses the complete numerical [five-generation study](../lineage-study/results.md). The original joint result remains negative. The learned rule estimates the value of reusing a proposal after its development record is available. A Scientist deciding on that proposal for the first time would have less information. No rule in this analysis acted on a live proposal or generated a descendant.

## Comparison on identical fifth-generation offers

Each row gives mean regret per period in percentage points. Lower values indicate better decisions. Each fit used only earlier generations from the other year and omitted the target path. The first fit used G2, the second G2–G3 and the third G2–G4. All three faced the same G5 decisions. Expanding a training window changes the observations available to a fixed estimator.

| Rule | 2021 | 2020 |
|---|---:|---:|
| Refuse every offer | 0.105241 | 0.119851 |
| Retain every offer | 0.073076 | 0.059979 |
| Original fixed gate | 0.092707 | 0.086919 |
| Sign of mean development gain | 0.082357 | 0.078853 |
| Pool development with observed groups | 0.081801 | 0.079938 |
| Repeat original development action | 0.081228 | 0.082542 |
| Fit through G2 | 0.080917 | 0.066797 |
| Fit through G3 | 0.073521 | 0.061305 |
| Fit through G4 | 0.073855 | 0.059256 |
| Fit through G4 with outcomes reassigned | 0.072297 | 0.059979 |
| Fit through G4 with development gain alone | 0.074745 | 0.059979 |

Every procedure had access to the same underlying observations within its information condition. A and B measure performance on the first two pairs of groups. C records the final two groups. We use H for total development gain on 48 groups. One unit in the development files equals four in the external rank files, so H is four times the sum of recorded development differences. Each group has 1,440,000 external units per percentage point. Regret for one offer equals the difference between the best of 0, B and B+C and the realized return, divided by 5,760,000. This scales the loss to one group over the two scored periods.

The [design](DESIGN.md) and [nested split clarification](NESTING.md) preceded the numerical fits. In the outer split the estimate of C uses 11 training paths. Each training label for admission uses a continuation rule estimated from nine paths. The excluded paths are the assessment path, the recipient and its potential donor. Earlier outcomes include counterfactual scores on rejected offers. The control moves B and C jointly to another slot within condition, generation and document set. This deterministic reassignment also moves outcomes into and out of missing submissions. It does not isolate the effect of corrupting valid proposals alone. The same historical development observations contribute to multiple paths and to both directions of the comparison.

## What changed

With the final fit, the mean savings relative to the reassigned control were **−0.001558** in 2021 and **+0.000723** in 2020. In 2021 the difference remained negative after every deletion of one target path or one document set. In 2020 the minimum after deleting one path was −0.000132. The minimum after deleting one document set was zero. These ranges describe sensitivity conditional on the fitted rules. They are not confidence intervals.

| Final fit | 2021 | 2020 |
|---|---:|---:|
| Document sets | 13 | 12 |
| G5 slots per set, including seven missing deliveries | 48 | 48 |
| Scored slot and set combinations | 624 | 576 |
| Missing deliveries repeated across sets | 91 | 84 |
| Refuse, withdraw, retain among delivered offers | 16, 43, 474 | 7, 0, 485 |
| Refuse despite positive C | 8 | 2 |
| Withdraw despite positive C | 20 | 0 |
| Retain despite negative C | 141 | 138 |
| Saving from refusal with identical continuation | 0.000000 | +0.000121 |
| Saving from withdrawal with identical admission | +0.001669 | 0.000000 |
| Saving relative to the same number of random withdrawals | +0.003951 | 0.000000 |

For every failed delivery the offer equals its parent and all gains are zero. The final fitted rule predicts retention on those zero vectors. This accounts for the nominal totals of 565 and 569 retained slots in the [action archive](result.json). There were seven missing logical deliveries within G5, not 175 separate failures. Repeated proposals, sets, paths and rotations do not provide independent samples. The uniform comparison draws withdrawals among the same admitted slots within each document set, including zero-gain failures. Each branch comparison changes a different decision. Their savings do not sum to the advantage over unconditional retention.

In 2021 the positive saving from withdrawal could turn negative after dropping one document set. In 2020 only seven decisions differed from unconditional retention. Six came from path 6 in the blind arm and one from path 11 in the mixed arm. Enlarging the training window increased savings over the reassigned control at both transitions only in 2020. The primary deletion condition covers the four comparator savings. The separate [exact audit](independent.py) additionally examines deletion stability for refusal and both withdrawal measures. Neither reading supports proceeding with this rule.

## Does the rule prefer whichever program is called new?

After the comparison above we exchanged the parent and candidate on every G5 offer, negating H, A, B and C. The fitted coefficients stayed fixed. This artificial [orientation check](orientation.json) asks whether the choice follows comparative evidence. It has no independent samples. Actual proposals have a direction and can reasonably carry a positive prior.

Among pairs with nonzero B or C, the learned rule retained the proposed side in **both directions in 291 of 484** comparisons in 2021 and **395 of 436** in 2020. When both directions received equal weight, mean regret was 0.085561 and 0.082108 for the learned rule, compared with 0.085259 and 0.074802 for pooling the available scores. A propensity to approve updates can look useful when proposals have positive average value. Robust choice between alternatives remains unproven.

## Reproduction

From the repository root, Python 3.10 or later can run the independent exact calculation using only the standard library.

~~~sh
python -B -E -S docs/rsi/decision-signal/verify.py
~~~

With NumPy available, run the floating point reproduction and focused checks.

~~~sh
python -B docs/rsi/decision-signal/verify.py --numpy
python -B docs/rsi/decision-signal/checks.py
~~~

The [input and output hashes](pins.json) normalize CRLF to LF. The verifier checks the original source matrices, rederives 18,000 action codes across 15 procedures and both years, and checks the 30 mean regrets. Optional NumPy reproduction compares every fitted coefficient, action and saved summary. See the [validation record](VALIDATION.md) and the separate [expert assessment availability audit](availability/README.md). No new language model calls, held-out relevance judgments or production changes entered this diagnostic.
