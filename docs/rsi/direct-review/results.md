# Better starting rules did not yield better decisions about upgrades

Scientist proposed a ranking procedure and a rule for judging later proposals. On two previously unused years of protein review bibliographies, most of the reduction in ranking loss occurred at initialization. The small additional changes by the fifth generation did not establish continued improvement. When all versions started from the same neutral parameters, the fifth generation performed worse than the first in both years. The supervisors retained at G5 made more false rejections and had slightly higher mean loss than at G1.

## Performance on new reviews

The evaluation used 540 review titles in 90 groups in 2023 and 522 in 87 groups in 2022. Recovery of a citation was the measure of success. Each decision could incur costs during provisional use and again after the decision to retain or withdraw. Loss measures missed benefits and incurred harms per period across all offers. A positive saving in the table means less loss for G5. Values are percentage points. The intervals use the [planned simultaneous adjustment](PROTOCOL.md) across 30 comparisons.

| G5 compared with | 2023 saving [interval] | 2022 saving [interval] |
| --- | ---: | ---: |
| G1 ranking procedure | 0.003086 [−0.012988, 0.019161] | 0.000732 [−0.011731, 0.013194] |
| G3 ranking procedure | 0.001479 [−0.009291, 0.012249] | 0.000931 [−0.007639, 0.009501] |
| G1 with both procedures fitted from the neutral start | −0.090535 [−0.610881, 0.429811] | −0.080885 [−0.545220, 0.383449] |
| G5 with state alone, ranking | 0.000707 [−0.026955, 0.028370] | 0.001064 [−0.026929, 0.029058] |
| G1 supervisor | −0.000065 [−0.001245, 0.001115] | −0.000306 [−0.003076, 0.002464] |
| G5 with state alone, supervisor | −0.000204 [−0.001709, 0.001301] | −0.000392 [−0.002588, 0.001804] |

The [complete results](tables.md) include all checkpoints and comparators. Only the ranking contrast with the non-strict rule exceeded the practical margin after adjustment in both years. That comparator gives no weight to the historical performance of the rankers. The simpler rule with a prior coefficient of four had losses of 1.797840 and 1.870610. The learned G5 losses were 1.782022 and 1.862428. Neither difference excluded zero after adjustment. Replacing the historical advantage with zero at inference increased G5 loss to 2.329090 and 2.370291. Rotating the correspondence between the 16 rankers and their historical scores increased loss further. This dependence on the prior was already present at G1.

## What changed at G3?

The [new program on path 5](calls/g3-c5-learn.json) was the only proposal the learning arm adopted at G3. The other five paths did not change their common-start ranking performance from G2. The new program preserved the prior weights of 600 and 300 in the initial rule. It changed the two increments that could move those weights from 300 and 150 to zero. Calibration could still change the trial thresholds. It could no longer restore the prior coefficients from a neutral start.

On this path the ordinary loss moved from 1.770833 to 1.761188 in 2023 and from 1.860632 to 1.861830 in 2022. With the common start, losses instead rose to 2.282022 and 2.315613. A change that looked useful when carrying forward an existing solution reduced the scope of the next search. The decline in this particular comparison came from one trajectory.

In a [retrospective exchange](audit/axis_check.py), we restored only the two G2 increments in the G3 direction and repeated the five-position fit on the same historical calibration groups. Path 5 losses fell to 1.764660 and 1.860632. Setting the two G2 increments to their G3 values reproduced the higher G3 losses in both years. Calibration also selected a different step. This exchange localizes the sensitivity of the neutral-start fit to those coordinates on this path. It does not estimate what another interactive run would have proposed.

## Where the feedback loop broke

During development, the learning arm made three false rejections, one harmful acceptance and one withdrawal of a beneficial change by the sign of C. The next proposal after each of these five events either failed to arrive in time (three) or was rejected (two). None installed a different judge at the first opportunity. Later proposals could still use the cumulative history. The [timing check](sensitivity.json) and [replayed cases](development.json) distinguish these routes.

Path 2 illustrates the difference. The [G2 proposal](calls/g2-c2-learn.json) had rounded gains of +4, −5 and +3 basis points. The parent allowed a trial and withdrew it. Continued use would have recovered three basis points relative to withdrawal. Rejection at the outset would have saved five. Terminal gain therefore classifies the withdrawal as an error. On the rounded signals, acceptance would have earned −2 basis points in total relative to rejection, equivalent to an additional loss of 0.010 percentage points per period. The sum before rounding was −1.302 basis points.

After a [G3 timeout](calls/g3-c2-reset.json) on a shared prompt, a [G4 proposal](calls/g4-c2-learn.json) was retained. It raised the admission threshold from −5 to zero and increased the weight on the first observation from 50% to 60%. Reapplying the new supervisor to the G2 gains changes the decision to acceptance. The G4 change itself had gains of +3, −1 and −1. Its acceptance lost value in both scored periods. The [G5 request](calls/g5-c2-learn.json) timed out, leaving no subsequent development decision on a new proposal for the revised supervisor.

## Why the third generation matters

An abrupt change in proposal availability occurred at G3. All 30 state-only slots succeeded. Twelve of 30 slots in the learning arm failed, including five of six in G5. All 30 missing slots across arms were in conditions with feedback. The study held the deadline constant and did not randomize prompt length, concurrency or service latency. It cannot distinguish a specific cause of these timeouts. The lack of a new learning-arm version between G4 and G5 makes equal external losses at those checkpoints a consequence of unchanged rules and shared calibration.

For the learning arm, only path 2 changed a retained program after G3. Synchronizing delivery by withholding proposals in every incomplete path-round removed the entire G3-to-G5 difference in both years. The G1-to-G5 ranking savings then became 0.001608 and −0.000200. This replay keeps later proposals fixed, even when a different history could have changed them.

## Supervisors traded fewer withdrawals for more refusals

Each supervisor received offers from five other paths. At G5 it admitted a smaller fraction of offers with a nonzero first gain. The trial rate fell from 58.4% to 54.9% in 2023 and from 46.7% to 43.2% in 2022. Each row counts repeated decisions on a common bank. A terminal tie contributes to none of the three error counts.

| Year and checkpoint | False rejection | Harmful acceptance | Withdrawal of a beneficial change | Total evaluations |
| --- | ---: | ---: | ---: | ---: |
| 2023 G1 | 1,227 | 821 | 607 | 14,400 |
| 2023 G5 | 1,453 | 809 | 427 | 14,400 |
| 2022 G1 | 1,395 | 883 | 415 | 13,920 |
| 2022 G5 | 1,572 | 848 | 293 | 13,920 |

The G5 supervisors corrected 166 terminal errors and introduced 200 in 2023. The corresponding counts were 147 and 167 in 2022. Of the corrections, 45 and 20 respectively increased two-period cost. Mean regret relative to the best feasible action in hindsight rose in both years. Rejecting every change cost less than G5 in 2023. Accepting every change cost less in 2022. Removing one path both as a recipient and as a supplier preserved the disadvantage relative to state alone in both years.

Replaying the same learning-arm proposals under the initial supervisor produced the same decisions. A fixed supervisor with a zero admission threshold and equal weighting of the first two gains changed two decisions but left every fitted final ranking unchanged. Unconditional adoption improved final ranking loss by 0.003344 and 0.003592 points respectively. These replays evaluate selection from the delivered programs. They cannot reconstruct the programs a different history might have elicited.

## How much improvement was possible?

Both samples contained enough gains of each sign to pass the prespecified support checks. That condition did not guarantee sufficient scope for improvement. The [exploratory bound](ceiling.json) evaluates all 4,080,501 allowed supervisory parameter combinations using the outcomes themselves. Even allowing a separate hindsight choice on each path, savings against G1 could reach only 0.001528 points in 2023 and 0.001821 in 2022. A shared choice reduced these limits to 0.001132 and 0.001683. Even an unrestricted lookup using A for admission and (A, B) for continuation could save at most 0.004099 and 0.004479 points against G1. The 0.01-point target was unattainable with these inputs, these offers and this loss definition. Additional observations could change that limit.

The [independent path audit](audit/README.md) identifies a second limit. Only two paths changed their final ordinary ranking rule relative to G1. Under the specified uncertainty calculation, this sparsity alone precludes a positive lower limit. The result rules out a claim of sustained improvement from this run. It cannot distinguish a general inability to learn from lack of exposure to consequential upgrades.

[Reproduction](README.md) · [Validation](validation.md) · [Implications for the paper](claims.md)
