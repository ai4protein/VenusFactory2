# Can a later program learn more from the same observations?

The target is a change in a published assessment, conditional on the two versions and the [entry requirements](COHORT.md). The outcome says nothing about the truth of the scientific claim. We fix the comparisons after [checking feasibility](ADMISSION.md) on completed manuscripts, before requesting programs or examining later changes. The aim is to test a mechanism of learning on a particular bibliographic task. A single publisher, one assignment of teaching manuscripts and one pair of waves for the order test limit the scope of inference.

## Observations and estimands

There are 12 writing blocks and 230 later targets. G1 is common to all trajectories within each block. The order comparison shares G1 through G3. These are shared observations, not independent repetitions. Use every block and every eligible target, with weight 1/12 per block and 1/230 per target. At each checkpoint predict each target once for each procedure after four observed library outcomes. Score probability forecasts with Brier loss, the squared difference between the probability and the binary outcome. Store losses in millionths. The following symbols denote losses except for A, which is a gain.

| Quantity | Definition on that target |
| --- | --- |
| C | Prediction from the latest valid draft, with no correction for the four observations |
| D | Prediction from the same draft with that correction |
| A | C minus D. A positive value means the correction helped |
| J | Loss of the action the draft recommends on the common final menu |
| E | Loss of the version actually in charge after the four choices in the succession experiment |
| F | As E, always retaining the G1 reviewer and its credit rule |
| P | As E, using the lowest cumulative loss on the completed prefix to choose |
| M | As J, with the two credit values set to zero at every choice |
| N | As E, setting credit to zero for each acting reviewer |
| U | As E, disabling the conditional correction for all versions |
| H | As J, retaining the G1 credit update but using the draft's other functions |
| V | As E, retaining G1 install, restore and credit functions for every version, while forecasting with each version's own functions |

At checkpoint g, E starts with G1 and offers G2 through g in order. Align the latest slot with the fourth decision, leaving earlier slots empty. Thus at G3 the offers occur at turns 3 and 4. An invalid formula gives an empty slot at its own position. If the first draft is invalid use the expert reference as initial version. An empty slot does not prevent return. The number and timing of offers change between checkpoints. E alone cannot establish learning to learn. V is a computational check on F, which must have the same installed versions and predictions. Modified reviews always use the actually generated proposals. They do not simulate what the writer would have proposed had it been trained differently.

Include every [reference forecast](DESIGN.md). Also report a simple adjusted rate based on the four observed outcomes alone, (sum + 1)/6. For J report the consequences of always keeping, always installing, returning where possible and otherwise keeping, and choosing by the least prefix loss. Use the best option in hindsight only to measure regret. Differences in J equal differences in regret because all reviewers see the same choices.

## Conditions for evidence

Orient gains upward. For losses, improvement is the earlier or comparison loss minus the putative improved loss. For the adaptation gain A use the reverse sign. Retain the earlier [planning margin](../evidence-availability/COMPARISONS.md) of 0.002 Brier units. It is not an estimated value of an editorial decision. For the three paired-history scores A, −D and −J, apply the following tests separately.

1. G5 must improve on G1 and on G5 under each of displaced and withheld feedback. Require an estimated improvement of at least 0.002 and a lower interval endpoint above zero for each of these three comparisons.
2. Both the slope using weights (−2, −1, 0, 1, 2)/10 on G1 through G5 and G5 minus G3 must have a positive lower endpoint.
3. For each adjacent comparison require a lower endpoint above −0.002. This allows a plateau but must exclude a decline as large as the margin.

**RQ3.** Require every test for A and −D. Also require a positive lower endpoint for A at G5 and an upper endpoint below 0.002 for C5 minus C1. This excludes increasing the measured gain by making predictions worse before seeing the observations. Separately compare D at G5 with each fixed forecaster. Improvement during the study is distinct from superiority to methods available without a writer.

**RQ4.** Require every test for −J. Also require the paired G5 reviewer to beat prefix loss selection on J by at least 0.002 with a positive lower endpoint. Report the number of harmful installs, erroneous keeps, missed installs, missed returns and harmful returns using the [same 0.001 convention](README.md). Record availability of each choice and absolute rates over all targets as well as the rate conditional on choosing that action. Show a missing conditional rate if an action is never chosen. Count changes in error rates and continuous loss, including ties. A rule that stops using an action can reduce its error count.

For a specific alternative require 20 distinct later targets where that alternative helps relative to keeping and 20 where it hurts, at the same 0.001 threshold on common menus, before interpreting that type of choice. For a claim about improved handling of an error, also require a decrease in that error's unconditional rate with a positive lower bound for improvement and an upper endpoint below 0.002 for the increase in mean excess loss from the complementary error. In that mean use zero outside the specified error event and the positive cost gap on the event, averaging over all targets. For harmful installs the complementary error is keeping when installation helps. For a harmful return it is keeping when return helps. For a missed change these definitions are reversed. Report abstention and availability even if these checks fail. A realized error on one manuscript need not be a mistake in expectation.

**Full succession.** For paired E at G5 require improvement of at least 0.002 and a positive lower endpoint against E at G1 and G3, E at G5 in each negative control, F, P, D at G5, and every fixed forecast other than the hindsight oracle. Use G5 over G1 for the principal contrasts of M, N, U and H, and compare each at G5 with the unmodified procedure. In particular, evidence for the contribution of the learned credit function requires both M and H to be worse than J at G5 by at least 0.002 with positive lower endpoints. Retain the frequencies of changed actions even when losses are similar.

## After the third draft

The primary order comparison concerns J. Compute the loss difference of the swapped history minus the paired history at G4 and G5. At G4 this contrasts receiving the third versus fourth wave at one point in the same trajectory. At G5 both histories have seen the same waves, but the second report is conditional on the preceding revision. A G5 effect would include that change in the contents of feedback. It does not isolate primacy or recency. For a difference at either checkpoint require its two-sided 97.5% interval to exclude zero and the absolute estimate to be at least 0.002. Require both for a difference persisting across checkpoints, with consistent direction. Report A, D and E for these comparisons descriptively.

Describe the separately estimated G2 to G3, G3 to G4 and G4 to G5 differences. For a specific decline require a loss increase of at least 0.002 with a positive lower bound for the increase. Call a weaker result uncertain. Report whether the affected advice changed, which choice gained frequency and how much each transition contributed to mean loss. For J at G3 and G5 separate changes in the install and restore scores together from changes in credit by crossing the old and new functions. Use the average marginal contribution over both replacement orders. Their sum must recover the observed change. The selection function only affects further writing. Replacing it during evaluation cannot identify the effect of changing the examples shown to a writer.

## Sampling uncertainty

Use paired crossed resampling. Draw 12 writing blocks with replacement and independently draw the 22 observed first-publication months with replacement, retaining whole months. Use the product of draw counts, renormalizing by the actual number of sampled targets so that the estimate concerns a manuscript, not an equally weighted month. Months are ordered by first publication from earliest to latest. Blocks are ordered by their zero-based integer index. The draw is shared by all contrasts. Use 50,000 replicates, NumPy PCG64 seed 331701, drawing the (50000, 12) array of block indices first and the (50000, 22) array of chronological month indices next, both int64 in row-major order. Report linear percentile endpoints, two-sided 95% unless specified above. The decision criteria are conjunctions. Intervals for the individual contrasts are pointwise and are not simultaneous discovery statements.

Repeat the main G5 versus G1, G5 versus G3 and the two order contrasts dropping each block, then each month in turn. Report the number of writing blocks showing an improvement. Check dependence on adjacent months with a circular resample of three consecutive observed months using seed 331702, drawing the blocks first and eight month starts, retaining the first 22 indices. Report support reuse and repeat the main contrasts without targets using the most frequently selected library manuscript, breaking ties by smallest anonymous key. Retain the count even if this removes all targets. No replacement or reselection is allowed.

Uncertainty is conditional on one shared library, the observed first versions, one fitting sample and one realized history of reports and calls. Temporal dependence, common authors or editors and the selection of revised manuscripts may remain. Independent publishers, a prospective evaluation and a direct estimate of a scientist's benefit are outside the experiment. No isolated contrast, incomplete round or cost difference is grounds to change the production rule.
