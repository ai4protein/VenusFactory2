# What changed when the reviewer learned from its mistakes?

Across 36 scheduled revisions after the shared start, calibrating the cumulative rule changed eight dispositions. Five changes improved the return and three reduced it. The losses outweighed the gains. The strongest dependence was on a single decision to start a trial, even though most of the cost accrued after installation.

This [retrospective replay](PLAN.md) uses the nine previously observed paths and preserves the parent in each recorded comparison. It tests how a different reviewer would have judged the same offers. Both the timing of the decisions and the interpretation of the four evidence periods differ from the earlier [study](../learner-revision/OPERATOR.md). The programs, observations and original study outcomes are unchanged. None of the decisions here affected the service.

## Changes on the recorded offers

Values are gains over each recorded parent in Brier basis points per paid period. The denominator is 36 scheduled offers times three periods. A refused or missing offer still counts. The historical delivery failure in sequence 0 with reassigned feedback at G4 contributes zero and supplies no observation. Negative values indicate a loss relative to leaving the parent in place. The same nine paths contribute to both score families.

| Review policy | Cumulative | Most recent | Changed decisions vs fixed, respectively |
|---|---:|---:|---:|
| Always refuse | 0 | 0 | |
| Always retain valid submissions | -0.14915 | -0.14915 | |
| Fixed cutoffs | -0.12027 | -0.08064 | 0, 0 |
| Learn from matched history | -0.13586 | -0.09570 | 8, 8 |
| Omit the whole-path check | -0.13586 | -0.09570 | 8, 8 |
| Rotate completed follow-ups | -0.09887 | -0.09113 | 4, 6 |
| Freeze after G1 | -0.12027 | -0.08064 | 0, 0 |
| Hindsight optimum | 0.03194 | 0.03194 | |

The fixed rules are sensitive to the choice of evidence. Neither matched learner exceeded its own fixed rule or the corresponding rotation control. Freezing after G1 changed numerical cutoffs on 12 cumulative and 23 recent-evidence offers relative to the fixed rules, with no change in disposition. The whole-path check protects against a [synthetic counterexample](../../../tests/rsi/test_sequential_review.py) but did not improve the average payoff of this historical replay.

| Matched learning minus fixed rule | G2 | G3 | G4 | G5 | G2 through G5 |
|---|---:|---:|---:|---:|---:|
| Cumulative | 0 | -0.14345 | 0.00577 | 0.07534 | -0.01559 |
| Most recent | 0 | -0.04841 | 0.00562 | -0.01746 | -0.01506 |

## A costly correction at G3

In sequence 0 with reassigned writing feedback, the G2 method scored -0.145968 at entry and was declined. Its later paired observations summed to +0.798919. In response to the two completed comparisons, the cumulative rule lowered its entry cutoff from zero to -0.145969. This admitted the next offer at -0.005197. Its trial yielded +0.137938. Installation exposed the reviewer to -4.002576 during monitoring. Restoring the parent then forfeited a potential +0.889272 on follow-up.

The realized difference from refusal was -3.864638 across the three paid periods, or -1.288213 per period. The best hindsight disposition was withdrawal after the trial. The total regret of 4.002576 comprises 3.113304 from installing and 0.889272 from restoring. Admission was beneficial under optimal subsequent decisions. In the actual replay it exposed weaknesses in those decisions. In both score families only the entry vote changed. Given entry, the fixed cutoffs would also have installed and then restored the method. This one delivery accounted for 92.10 percent of the cumulative learner's gross losses against its fixed rule and 84.38 percent of the recent-evidence learner's.

## Which changes mattered?

After observing these results, we computed all eight combinations of learned and fixed cutoffs for each recorded offer. We averaged the marginal effect of changing each cutoff over all six orders of replacement, holding that offer's history fixed. This allocates the difference between two policies. The hindsight costs above instead compare reached actions against the best attainable sequence of actions.

| Contribution to the change | Entry | Installation | Retention |
|---|---:|---:|---:|
| Cumulative | -0.0352123 | +0.0196482 | -0.0000216 |
| Most recent | -0.0361170 | +0.0210560 | 0 |

Omitting one delivery at a time changed the sign of both contrasts only for the G3 delivery described above. The cumulative estimate ranged from -0.035063 to +0.020775 and the recent-evidence estimate from -0.042088 to +0.021315. Removing one entire path reversed both signs only for that same path. Removing one writing sequence reversed both signs only for sequence 0. These checks omit terms when averaging the recorded returns and keep the calibration histories intact. All cases remain in the primary replay. A common generation of onset cannot be inferred from this pattern.

## Replication

From this directory with Python 3.12 or newer, run the following commands. All inputs are local public files.

```
python -B -S -W error replay.py --verify
python -B -S -W error influence.py --verify
```

[Individual decisions](replay.json) include the evidence vectors, calibrated cutoffs, votes, losses and summary denominators. Multiply the denominator by six for the summed marginal contributions in [the sensitivity analysis](influence.json). An independent implementation checked all 450 entries and 150 summaries against the historical paired group scores. The two methods with and without the joint payoff screen have identical fitted cutoffs and final dispositions in every recorded case.

The earlier experiment paid for 39 physical requests. Three first-generation submissions are each shared across three conditions. Its reported total of 854,604 tokens includes one invalid delivery. This analysis made no additional model requests. An exploratory schema query treated the eight stored numbers as a dictionary and failed before replay. The first replay attempt stopped because the frozen control had disabled learning before G1. The checkpoint check identified a disagreement on three cumulative and six recent-evidence paths. The corrected control fits the first record and then freezes. Neither failed inspection wrote results or changed the inputs.

## Stability check after inspecting the failures

We will test how much responsiveness is lost if a change must survive the removal of any one completed case. At each stage compare the full calibrated cutoff and every calibration from the same prior with one completed case omitted. Adopt the cutoff closest to the prior if all move in the same direction. Otherwise retain the prior cutoff. This changes a vote only when every fit supports the change at the current score. Recheck joint payoff for the combined cutoffs and keep the prior in a tie or loss. Include a comparison with the initial joint-payoff screen alone, fixed review, and the same omission rule with rotated completed follow-ups. Track all opportunity costs, abstentions from changes, and the cost of blocking both useful and harmful changes. Use the same historical paths and denominators. Selection of this check followed observation of the G3 example. Only an independent evaluation could assess whether it improves transfer.

## The stability requirement prevented all behavioral changes

Requiring every fit to support a change reproduced the fixed dispositions on all 36 scheduled revisions for both families under both feedback assignments. Even the shadow votes were identical. For the cumulative rule, matched feedback changed the fitted cutoffs on four of 35 valid comparisons. For recent evidence it changed five. No score crossed the revised boundaries.

| Rule and pairing | Beneficial changes blocked | Harmful changes blocked | Benefit forgone | Loss avoided |
|---|---:|---:|---:|---:|
| Cumulative, matched | 5 | 3 | 0.02327 | 0.03885 |
| Cumulative, rotated | 3 | 1 | 0.02170 | 0.00031 |
| Recent, matched | 4 | 4 | 0.02735 | 0.04241 |
| Recent, rotated | 3 | 3 | 0.00238 | 0.01288 |

Benefits and losses use the same denominator as the primary replay. With at most four completed offers, the historical data give little support for responses that survive deleting one offer. Neither unrestricted calibration nor unanimity demonstrated reliable adaptation. A future comparison should supply several independent observations of each error before evaluating a change and test for both avoided losses and missed gains.

Run `python -B -S -W error stability.py --verify` for the [full record](stability.json). This analysis was added after the adverse historical finding. Both the learned policy and this stability check remain offline.
