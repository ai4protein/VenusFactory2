# Linking previous errors to proposals changed decisions without improving transfer

## What changed after the first round?

All six first requests proposed the same rule. It passed every proposal to the second check, then chose the new ranking if the average of the two gains was positive. The initial rule required both gains to be positive. Four development partitions admitted this replacement. The other two rejected or reversed it. Mean regret fell from 4.213 to 3.958 percentage points **before the three feedback conditions diverged**.

From G1 to G4, regret rose by 0.012 points in the linked arm. Its largest deterioration occurred at G2. The small subsequent gains did not recover that loss. All 18 later proposals in the shuffled arm were declined. Consequently the comparison with shuffled feedback and the comparison with G1 are identical on this sample. They supply one numerical finding.

| Mean regret in percentage points, lower is better | G0 | G1 | G2 | G3 | G4 |
|---|---:|---:|---:|---:|---:|
| Linked outcomes | 4.213 | 3.958 | 3.983 | 3.982 | 3.970 |
| Shuffled outcomes | 4.213 | 3.958 | 3.958 | 3.958 | 3.958 |
| Current rule only | 4.213 | 3.958 | 3.831 | 3.831 | 3.831 |
| Empirical learner | 4.213 | 3.958 | 3.983 | 3.966 | 3.987 |

Always retaining the incumbent cost 4.399 points. Always accepting the candidate cost 7.683. The fixed average of the two checks cost 3.831. At G4 all six current-rule paths made the same final choices as this simple average on the evaluation panel. Agreement on this panel does not establish that the rules are equivalent elsewhere.

## Independent question groups and new comparisons

Of 673 protein-related questions, 363 were allocated to development, 255 were reserved for later evaluation and 55 belonged to families spanning both periods. One early family per partition and one later family were left over after grouping. The 80 disjoint triples comprised 84 questions for the first check, 82 for the second and 88 for measuring the outcome. The six paths used the same triples. Fourteen previously unseen comparisons involved combinations of existing ranking methods.

Among 1,120 directed comparisons, the candidate helped in 203, hurt in 287 and tied in 630. Of the 80 triples, 50 had at least one beneficial change, 59 at least one harmful change and 49 both. The prespecified support condition was met. The 6,720 linked path comparisons do not constitute 6,720 independent replicates.

| Reduction in regret with linked outcomes, pp | Estimate | Adjusted interval | Removing shared candidate articles |
|---|---:|---:|---:|
| Against shuffled outcomes | −0.012 | −0.435 to 0.412 | −0.085 |
| Against current rule only | −0.139 | −0.834 to 0.556 | −0.281 |
| Against empirical learning | +0.017 | −0.208 to 0.242 | +0.034 |
| Against G0 | +0.243 | −1.169 to 1.655 | +0.306 |
| Against G1 | −0.012 | −0.435 to 0.412 | −0.085 |
| Later gain minus earlier gain | −0.217 | −1.588 to 1.154 | −0.340 |

All six approximate simultaneous intervals contain zero. The upper limits against the three other arms fall below the study's one-point target. In the comparison with shuffled feedback, deleting one ranking change at a time gave estimates from −0.120 to +0.054 points. Deleting one triple gave −0.047 to +0.018 points. Removing article overlap preserved the direction of each estimate. These comparisons provide no evidence of sustained improvement or acceleration under the [prespecified decision standard](PROTOCOL.md).

## Which improvements were lost?

There are two levels of error. On individual ranking changes at G4, false acceptance contributed 1.261 points of regret in the linked arm, false rejection 0.621 and erroneous reversal 2.088. Comparing linked with shuffled feedback, 1,428 of 6,720 action labels differed, 799 changed the final ranking and 313 changed the measured loss. The linked arm won 164 comparisons and lost 149. Its losses outweighed its wins.

At the level of **upgrading the rule itself**, we evaluated each proposal relative to the actual parent on the later panel. The linked arm made 18 proposals after G1, with 17 distinct parameter sets. Of 11 beneficial proposals, three were accepted, two rejected and six reversed. Four of six harmful proposals were accepted. One accepted change had offsetting effects. Each repeated proposal counts as a decision opportunity.

| Linked path, pp per slot | Mean gain of all proposals | Positive gains available | Gains missed | Losses accepted | Realized gain |
|---|---:|---:|---:|---:|---:|
| G2 | +0.0526 | 0.0775 | 0.0775 | 0.0249 | −0.0249 |
| G3 | +0.0393 | 0.0739 | 0.0542 | 0.0185 | +0.0012 |
| G4 | +0.0143 | 0.0351 | 0.0231 | 0.0000 | +0.0120 |

Realized gain equals positive gains available less gains missed and losses accepted. The largest missed opportunity after G1 recurred. On path 5 at G2 and G3, the proposal would have let the first check decide by itself. The incumbent required both checks to pass. The first development block opposed the change by 132 and 262 basis points respectively. The second supported it by 242 and 235 basis points. Both times the first check vetoed the proposal. The same proposed change would have reduced later regret by 0.243 points each time. These two missed opportunities concern one comparison on the same evaluation panel.

Path 4 illustrates the opposite error. Its G3 incumbent put all weight on the first check. The proposed rule reduced that weight to 60%, relaxed the veto and changed a threshold for zero first gains and positive second gains. The two development blocks gave gains of +36 and −217 basis points. The incumbent admitted the change despite the second loss. Later regret increased by 0.096 points. The [decomposition](secondary.md) is conditional on the earlier path. Summing proposed gains cannot predict the result of always adopting the latest proposal.

## Implications for research use

The method recovers articles already cited in a reference list. With an allowance of 20 positions, mean recovery on the 80 outcome families was 41.81% for linked decisions and 41.95% for current-rule decisions. Choosing the better of the two rankings after seeing each outcome would have recovered 45.78%. Using the provider's original ranking throughout recovered 48.05%. The provider was not offered in every pair. A [post hoc analysis](choice_set.md) found that the original ranking beat both options in 235 comparisons, whereas a candidate beat the original in 102. The choice set itself therefore limits what more accurate decisions could achieve. These data give no reason to replace the original ranking in routine use.

The model received a reconstruction of earlier errors under its current rule. Before G4 this replay changed 484 of 4,740 earlier choices relative to decisions under the then-current rule. Future work should distinguish memory of actual failures from retrospective evaluation of a new rule. The present experiment cannot attribute the result to this difference.

The data support a separation between proposal quality and admission quality. They do not establish that exposure to history improves the capacity for self-improvement, that a new biological hypothesis is correct or that any protein-level outcome improves.

[Analysis plan](PROTOCOL.md) · [Secondary analyses](secondary.md) · [Full estimates](results.json) · [Decisions](decisions.json) · [Upgrade outcomes](upgrades.json) · [Sensitivity](sensitivity.json) · [Reproduction](README.md) · [Verification](verification.md)
