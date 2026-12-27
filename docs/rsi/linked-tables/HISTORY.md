# What changed in retrospective approval decisions?

The new learner was evaluated on the last, previously exposed panel of a published abstract navigation study. The 78 journals formed 60 observed author components. The questions concern locating a noun in a structured abstract. None asks whether a protein has a particular property. The [integration design](HISTORICAL.md) reuses anonymous counts. There were no new model requests or new articles in this comparison.

For each locator pair, count a window win when one method answers more of two questions correctly. Optimize signed window wins in training. Then count actual correct answers on the same evaluation blocks for every generation. Reusing 312 scored papers across three locator pairs and both orientations yields 1,872 scored positions. The common trial diagnostic uses 936 W2 positions. All seven rotations reuse development or approval sets in other folds. The scores describe what changed on the exposed data.

## Results

| Active strategy or intervention | G0 | G1 | G2 | G3 |
|---|---:|---:|---:|---:|
| Aligned feedback | 1,587 | 1,578 | 1,586 | 1,589 |
| Rotated W2 feedback | 1,587 | 1,581 | 1,588 | 1,593 |
| Entry only, aligned | 1,587 | 1,578 | 1,585 | 1,591 |
| Entry only, rotated | 1,587 | 1,582 | 1,587 | 1,587 |
| Aligned entry with initial retention restored at evaluation | 1,587 | 1,578 | 1,586 | 1,585 |
| Aligned proposed rule before review | 1,587 | 1,591 | 1,594 | 1,593 |
| Aligned active rule, forced W2 only | 791 | 791 | 792 | 795 |

The approved policy ended two correct answers above the shared start, four below rotated feedback and two below learning only entry. Signed net window wins relative to the incumbent were +3, -4, 0 and +3. The gain in article counts is consistent with unchanged net window wins because a win may be by one or two answers. Always using the incumbent scored 1,585 overall and 801 on W2. Under common forced trials, G3 retention scored six fewer W2 answers than always restoring the incumbent. These observations do not establish sustained improvement.

Replacing retention at evaluation answers a different question from training with frozen retention. At G3, keeping the fitted entry decisions and swapping in initial retention reduced the total by four. In stored pair order, forward then reverse, the contributions of fitted retention were -1, 0, 0, 0, +1 and +4. One orientation contributed the entire net difference. Training only entry changed the entry decisions themselves, giving a higher total than joint training.

## Which approvals mattered?

The [approval audit](approvals.py) independently evaluates the learned sign expressions using the original two-paper counts. Each generation has 42 decisions across seven rotations, three locator pairs and two orientations. The unit here is a rule update for a block, distinct from an individual decision to install a locator in a journal. Reversal restores one or both earlier rule components. A competing submission at that time remains recorded and unevaluated by the supervisor.

| Generation | Same proposal | Changed proposal rejected | Full / partial installation | Reversal | Gain from installations | Gain from reversals | Forgone change on rejected proposals |
|---|---:|---:|---:|---:|---:|---:|---:|
| G1 | 7 | 26 | 7 / 2 | 0 | -9 | 0 | +13 |
| G2 | 7 | 22 | 6 / 4 | 3 | 0 | +8 | +10 |
| G3 | 5 | 19 | 6 / 3 | 9 | +3 | 0 | +1 |

Each change compares a decision with the current parent on the same evaluation block. Forgone change counts the signed benefit that the rejected submission would have delivered there. These are single-step contrasts. Installing a rejected submission could have changed later proposals.

All three G2 reversals helped. Of nine G3 reversals, three helped, two hurt and four tied. The three G3 points gained came from new installations. Of 19 changed G3 offers that were rejected, six would have helped, four would have hurt and nine tied. Approval reduced useful changes as well as harmful ones. Submitted quality alone overstates the performance of the operating rule.

## Strength of the rotated control

Shifting W2 one place in each block left 42, 66 and 47 of 78 differences unchanged for the three locator pairs in either orientation. For pair two the shift changed no block's sums by W0 and W1 sign. All seven blocks changed for each of pairs one and three. Across the 42 contrasts, aligned and rotated joint learning submitted identical rule trees 19, 17 and 15 times at G1 to G3. Their active rules matched 37, 31 and 25 times. This control is weak in one pair and after approval. It cannot isolate every effect of historical feedback.

The numerical [rotations](historical.json) include both score scales and the [approval breakdown](approvals.json) separates unchanged offers, full changes, partial changes, refusals and reversals. Independent reimplementation of the sign tables reproduced the disaggregated and aggregate scores. These are descriptive development results only.
