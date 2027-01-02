# How the reviewer changed its decisions

The [common menu](DESIGN.md) gives reviewers the same options and forecast probabilities on each manuscript. They can recommend keeping the current version, installing a proposal or returning to the preceding version when one is available. The loss of this advice, J, fell from 0.229613 to 0.223299 between G1 and G5. All 12 blocks showed a reduction. They reviewed the same manuscripts. Resampling blocks and months together gave a 95% interval from −0.010102 to 0.022689 for the improvement.

## What was chosen?

Each row contains 2,760 final decisions on the same 230 manuscripts. An installation was available on every occasion. Return was possible in 2,088 decisions. An error requires at least 0.001 Brier loss relative to the relevant alternative. A missed gain after keeping can apply to both alternatives. The final column counts their union.

| Generation | Keep | Install | Return | Harmful install | Harmful return | Missed install | Missed return | Keep with a missed gain |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| G1 | 1,490 | 797 | 473 | 449 | 297 | 806 | 446 | 1,071 |
| G2 | 1,362 | 968 | 430 | 487 | 274 | 704 | 438 | 890 |
| G3 | 1,304 | 1,177 | 279 | 537 | 145 | 593 | 392 | 711 |
| G4 | 1,190 | 1,239 | 331 | 573 | 202 | 555 | 384 | 685 |
| G5 | 1,198 | 1,212 | 350 | 600 | 223 | 607 | 402 | 732 |

Installing would improve on keeping on 111 distinct manuscripts and worsen the result on 118. The corresponding numbers for returns were 80 and 93. All four counts met the [opportunity requirement](HYPOTHESES.md). The table below uses G1 minus G5 for unconditional rates and mean excess loss. Positive values indicate fewer or less costly errors at G5. The loss column counts zero outside the error. Both intervals are pointwise 95% intervals.

| Event | Rate reduction | Interval | Excess loss reduction | Interval |
| --- | ---: | --- | ---: | --- |
| Harmful installation | -0.054710 | [-0.134284, 0.027903] | -0.003386 | [-0.014972, 0.008621] |
| Missed installation | 0.072101 | [0.013618, 0.137955] | 0.002410 | [-0.005187, 0.010291] |
| Harmful return | 0.026812 | [-0.005674, 0.060284] | 0.003686 | [-0.000328, 0.008362] |
| Missed return | 0.015942 | [-0.033053, 0.073398] | -0.006785 | [-0.014753, 0.000881] |
| Keep with a missed gain | 0.122826 | [0.052082, 0.198682] | 0.003494 | [-0.005806, 0.012992] |

The reviewer missed fewer beneficial installations, but the number of harmful installations rose. Their fraction among installations fell from 56.3% to 49.5% as the reviewer installed more often. Harmful returns fell in number while their fraction among returns rose from 62.8% to 63.7%. None of the four error-specific claims met both the reduction and complementary cost requirements. [Full counts and conditional rates](trajectories.json) distinguish these denominators.

## Why did J change after G3?

On 913 of 2,760 decisions, the recommended action differed between G3 and G5. The new recommendation reduced loss in 367 and increased it in 546. The gains were larger on average than the losses, yielding a mean reduction of 0.004212 across all decisions (−0.000326 to 0.008872). The final column sums to the mean improvement before rounding.

| G3 | G5 | Changed | Helped | Hurt | Contribution |
| --- | --- | ---: | ---: | ---: | ---: |
| Keep | Install | 292 | 120 | 172 | 0.001263 |
| Keep | Return | 148 | 50 | 98 | 0.000512 |
| Install | Keep | 252 | 100 | 152 | 0.001548 |
| Install | Return | 72 | 31 | 41 | 0.000410 |
| Return | Keep | 82 | 32 | 50 | 0.000216 |
| Return | Install | 67 | 34 | 33 | 0.000264 |

The [function exchange](HYPOTHESES.md) assigned 0.002374 of the mean reduction to changes in installation and return scores (−0.001509 to 0.007210) and 0.001838 to changes in the credit update (−0.002907 to 0.006007). These contributions average over the two orders of replacing functions. Both intervals include zero.

| Common choices at G5 | Improvement over comparator | 95% interval |
| --- | ---: | --- |
| Select by lowest loss on the observed cases | 0.011333 | [0.001493, 0.022503] |
| Always keep | 0.009286 | [-0.000901, 0.018713] |
| Always install | 0.013244 | [-0.000093, 0.028917] |
| Return if possible, otherwise keep | 0.004035 | [-0.017453, 0.024638] |
| Remove all credit | 0.002890 | [-0.014506, 0.021022] |
| Retain the G1 credit update | 0.001993 | [-0.013763, 0.018470] |

The fifth reviewer outperformed selection by earlier loss. Evidence that it improved over the first reviewer, the control histories or the two modified credit rules remained inconclusive. [All action transitions](actions.csv) include unchanged recommendations.

## Does a recent mistake influence the next choice?

After observing the fourth earlier case, the program updates a credit value for each available alternative. We [removed individual terms](LAST_ERROR.md) in the last update for just one alternative at a time. An event qualifies when it concerns an action taken or a change declined by keeping and has an absolute gain or loss of at least 0.001. A keep can contribute two events. The earlier case remains visible through the other inputs.

| Common menu | Events | Credit changed | Choice changed | Ordinary rule helped | Ordinary rule hurt |
| --- | ---: | ---: | ---: | ---: | ---: |
| G1, remove error code | 3,411 | 818 | 2 | 1 | 1 |
| G1, remove four outcome terms | 3,411 | 2,962 | 71 | 25 | 46 |
| G3, remove error code | 3,871 | 414 | 1 | 0 | 1 |
| G3, remove four outcome terms | 3,871 | 2,135 | 73 | 34 | 39 |
| G5, remove error code | 3,656 | 9 | 0 | 0 | 0 |
| G5, remove four outcome terms | 3,656 | 1,064 | 6 | 3 | 3 |

At G5, removing only the error code altered nine credit values and no choices. Removing the four outcome terms altered six choices, of which three benefited from the original update and three did worse. On 858 events matched by the same action and alternative at G1, G3 and G5, the corresponding choice changes after removing the four terms were 10, 14 and 3. The composition of this subset depends on the policies.

Removing **all** credit throughout the review altered 1,793 final choices at G5. The difference between that figure and six reflects different interventions. The first removes an entire state variable. The second changes one input group to one update and leaves all earlier state and observations available. [Event-specific counts](signals.csv) include helpful actions and harms avoided.

## Did report order explain the change?

The two histories shared every draft through G3. At G4, receiving wave three instead of wave four improved J by 0.000145 (97.5% interval −0.004909 to 0.007032). After seeing both waves the estimate was 0.001553 (−0.003124 to 0.007395). The two reviewers made different recommendations in 625 and 683 cases, respectively. Neither comparison established an effect meeting the 0.002 margin. The latest draft's corrected forecast favored the original order at G4 by 0.003356 (descriptive 95% interval 0.000361 to 0.007151), with an estimate of −0.001234 at G5 (−0.003826 to 0.000905). The second report depended on the preceding revision. These results concern this pair of waves.

## What changed when the winner took charge?

In the succession experiment the incumbent reviews the next offer. At G5, the final decision retained the incumbent 2,043 times, installed the fifth version 536 times and restored a predecessor 181 times. G1 supplied 1,549 final forecasts, G2 supplied 110, G3 supplied 301 and G4 supplied 264. [The version matrices](transitions.json) distinguish the reviewer at the last choice from the version it selected.

The procedure lost 0.220866 on average. Relative to the frozen G1 reviewer its improvement was −0.000834 (−0.003105 to 0.001272). Relative to directly using the latest corrected forecast the improvement was −0.004062 (−0.012743 to 0.006056). Removing the last error code changed two decisions in 3,209 qualifying events. Both involved a previously missed installation and both favored removal. Removing all four outcome terms in that last update changed 40 decisions. The original update helped in 16 and hurt in 24. The event counts describe sensitivity on the recorded histories and give no independent estimate of the effect of learning a new rule.

[Study results](RESULTS.md) · [Correction and budget checks](FEEDBACK.md) · [How decisions are scored](STATISTICS.md)
