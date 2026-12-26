# Recorded errors did not establish sustained gains in external literature decisions

Scientist changed its admission rule more often with historical feedback than with state alone. The added changes did not yield a sustained reduction in decision loss or better retained rankings by G5. The clearest favorable trajectory arose when judging a fixed set of historical rule replacements. An empirical rule did better on that comparison, and the pattern did not transfer to a [second collection with trial costs](../withdrawal-study/results.md).

## Study population

The [development set](development.json) contained 673 protein-related BioASQ questions in 570 families. Sixty families selected the reference. Word coverage and its combination with character trigrams tied at 10.50% top-ten credit. The prespecified ordering selected word coverage. The remaining 510 families supplied the admission checks and delayed outcomes. Six chains reshuffled the same historical families.

After [publication exclusions](exclusions.md), the [expert inventory](inventory.json) included 279 eligible seed titles and 14,394 candidate positions in 151 connected families. The evaluation used 50 triples of distinct families, leaving one family unpaired. The 15 challenges and six assignments within each triple were repeated measurements. Of the 50 triples, 48 contained a beneficial alternative and 46 contained a harmful one. All paths used the same triples.

## Decisions and retained rankings

Regret is the credit lost by choosing the worse ranking on the outcome family. It is measured in percentage points. The ranking score is the mean credit among the ten papers retained per query, with half credit for partial relevance. Each family receives equal weight. The [full results](results.json) include both rating schemes, all fixed rankings and every proposal.

| Arm | G0 regret | G1 | G2 | G3 | G4 | G5 | Retained G5 credit (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Recorded history | 2.9464 | 2.9337 | 3.1206 | 3.2118 | 3.2116 | 3.2625 | 57.829 |
| Current-rule replay | 2.9464 | 2.9337 | 2.9547 | 3.2512 | 3.1629 | 3.2903 | 58.278 |
| Permuted outcomes | 2.9464 | 2.9337 | 3.1251 | 3.2966 | 3.3229 | 3.3061 | 57.806 |
| State alone | 2.9464 | 2.9337 | 2.9337 | 2.9210 | 2.9210 | 2.9464 | 57.696 |
| Empirical | 2.9464 | 2.9464 | 3.2753 | 3.4290 | 3.3725 | 3.3725 | 57.775 |

The record arm retained 57.351% credit at G0, 57.909% at G1 and 57.829% at G5. An equal mixture of all five components scored 58.214%. TF–IDF alone scored 59.216%, the largest value among the 16 fixed rankings on this panel. This last comparison uses hindsight. The original provider order was unavailable on the external pool.

## Eight prespecified contrasts

Positive values favor recorded history or greater late gains. The [protocol](PROTOCOL.md) uses approximate 95% simultaneous intervals across the eight contrasts, with six path means and 50 triple means. The final column removes the entire triple containing the largest family of 69 seeds.

| Contrast | Gain (pp) | Adjusted interval | Largest triple removed |
|---|---:|---:|---:|
| Regret reduction vs replay | +0.028 | −0.390 to +0.445 | +0.028 |
| vs permuted | +0.044 | −0.368 to +0.455 | +0.041 |
| vs state alone | −0.316 | −1.919 to +1.286 | −0.333 |
| vs empirical | +0.110 | −0.482 to +0.702 | +0.109 |
| vs shared G1 | −0.329 | −1.922 to +1.264 | −0.345 |
| Late minus early gain | +0.227 | −1.245 to +1.700 | +0.226 |
| Retained credit vs state alone | +0.133 | −0.962 to +1.228 | +0.126 |
| Retained credit vs shared G1 | −0.080 | −2.196 to +2.035 | −0.092 |

All intervals included zero. The early and late windows both showed deterioration in the graded analysis. Regret increased by 0.278 points from G1 to G3 and by 0.051 from G3 to G5. The positive difference between gains reflects slower deterioration. The protocol's one-point target was not attained. Several intervals still permit an effect of that size in either direction.

Under strict credit the record arm's regret fell from 3.720 at G1 to 3.679 at G5. The corresponding gain of 0.041 points had an adjusted interval from −1.952 to +2.035. The signs of the contrasts against G1 and state alone changed with the rating definition. All eight strict intervals included zero. The evidence supports neither consistent improvement nor consistent harm across definitions.

## Where the losses arose

The graded trajectory first worsened at G2. The [decision decomposition](diagnostics.json) explains the further G3 increase on common challenges. Harm from accepting a worse ranking fell from 1.421 to 1.235 points. Missed gains after the second check rose from 1.699 to 1.977. The latter increase exceeded the former decrease by 0.091 points. At G5 the two components were 1.643 and 1.620 points.

The separate audit of proposed changes follows each recorded parent. Of 24 rule changes following G1, six helpful changes were accepted, three helpful changes were vetoed, nine harmful changes were accepted and six harmful changes were vetoed, as judged on the external panel. The resulting mean loss increase was 0.082 points per step. These retrospective labels differ from the development outcomes visible to the model.

The 24 ranking proposals included 11 weight combinations outside the fixed menu after proportional rescaling. Seven helpful changes passed and 14 were vetoed. One harmful change passed. The ranking steps contributed +0.231 credit points per step. Returns to the reference contributed −0.251, including eight harmful returns and no beneficial return. One of six paths ended with weights outside the menu. The components sum to the observed change after G1 when averaged over four steps. Different choices earlier would have changed later proposals.

## What the paired continuations isolate

The [24 matched parents](forks.md) generated 48 additional requests. The historical and replay prompts differed for 1, 4, 6 and 6 parents at G2 through G5. Reassessing a fixed history under the current rule changed 0, 9, 15 and 20 earlier action labels, respectively. The comparison holds the original signals and parents fixed.

| Paired parents | Pairs | Proposed regret gain | Retained regret gain | Proposed credit gain | Retained credit gain |
|---|---:|---:|---:|---:|---:|
| All | 24 | +0.0149 | +0.0392 | +0.0346 | +0.0012 |
| Different prompts | 17 | +0.0127 | +0.0470 | +0.0313 | −0.0159 |
| Identical prompts | 7 | +0.0202 | +0.0202 | +0.0426 | +0.0426 |

All gains are in percentage points. In [the full sample](forks/results.json), retained regret favored recorded history in seven pairs, favored replay in two and tied in 15. Retained credit tied in 20. The range after deleting one path was +0.0172 to +0.0619 for the regret reduction and −0.0530 to +0.0694 for the credit gain. Identical prompts also produced different results. This descriptive contrast concerns one step on selected parents.

## Judging rule replacements

On the [separate historical challenge](challenge.md), the six recorded paths had mean regret of 0.401, 0.347, 0.341, 0.317 and 0.288 points at G1 through G5. These 18 slots represented 17 distinct substitutions and were evaluated on 16 groups drawn from the same RELISH evidence. At G5, replay scored 0.292, permuted feedback 0.289, state alone 0.404 and the empirical rule 0.273. The record advantage over replay ranged from −0.0015 to +0.0094 after deleting a group. The corresponding range against permuted feedback was −0.0025 to +0.0063. The [observed improvement](challenge.json) cannot be attributed specifically to correct historical error assignment.

A [restricted sign-based diagnostic](capacity.md) gave a regret of 3.454 using historical checks directly. Fitting the nine sign cells and evaluating on the same external observations gave 2.772. Leaving one external triple out at a time gave 3.075. Always taking the alternative scored 2.806 and always retaining the reference scored 3.716. The same-sample minimum describes only that restricted rule family. Both external fits use expert outcomes and cannot serve as deployment baselines.

[Reproduction](README.md) · [Validation](validation.md) · [Manuscript implications](claims.md)
