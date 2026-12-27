# Historical trial costs and the limits of feedback

When Scientist decides which revision to try, the cost of the trial can change the sign of the decision. A favorable final period can follow a trial that costs more than it can recover. Conversely, a trial can pay for itself even if the revision is then withdrawn. A score that uses only the final period omits both possibilities.

This analysis is a retrospective comparison on the [seven-year development data](../venue-editor/README.md). It reuses 360 journals and 235 successful distinct offers from 244 attempts. The [record](registration.json) preserves the nine excluded failures. We crossed 60 groups of six journals with the 235 offers to construct 14,100 dependent cases. The historical proposal authors could see parts of the same study. The crossing supplies evidence about measurement, not new prospective research tasks.

## Refusal

Among 6,920 refusals by the reference rule, the direction of the final gain and the value of forcing a trial disagreed in **3,232 cases (46.71%)**. The forced trial pays its B-period cost or benefit. It collects C only if the same rule would have retained the revision. This action can be computed because the archive has both B and C even for refusals.

| Reference refused | Forced trial beneficial | Forced trial nonpositive | Total |
|---|---:|---:|---:|
| Positive final gain | 1,837 | 1,825 | 3,662 |
| Nonpositive final gain | 1,407 | 1,851 | 3,258 |
| Total | 3,244 | 3,676 | 6,920 |

Positive final gain is the earlier definition of a terminal error after refusal. That definition has not changed. We separately ask whether altering the decision to initiate a trial would have helped while holding the rule for continuation fixed. A more optimistic retrospective reference chooses continuation with perfect knowledge of C. Under that reference, 4,606 refused changes had potentially profitable trials. The gap of 1,362 cases between 4,606 and 3,244 measures the dependence of these opportunities on the ability to choose correctly at the second stage.

## Withdrawal and retention

Every withdrawal under the reference occurred after a negative trial. The rule requires a positive first observation and a nonpositive cumulative observation to withdraw. The trial is already paid for when the second decision is made. Continuing would have increased the loss on 633 withdrawals, recovered some value on 651 and made no difference on four. A positive C need not offset a negative B. After acceptance, 2,797 of 5,892 trials had a negative final period. In 278 more cases, the final period was nonnegative and the two-period return still fell short of refusing the trial.

| Reference action | Cases | Terminal errors | Positive two-period regret | Terminal error without regret | Regret without terminal error |
|---|---:|---:|---:|---:|---:|
| Refuse | 6,920 | 3,662 | 4,606 | 767 | 1,711 |
| Withdraw | 1,288 | 651 | 1,288 | 0 | 637 |
| Accept | 5,892 | 2,797 | 3,075 | 0 | 278 |
| All | 14,100 | 7,110 | 8,969 | 767 | 2,626 |

## Attributing regret

The [protocol](PROTOCOL.md) splits hindsight regret into error in starting a trial and error in continuing it. The entry component assumes that every trial can later receive the better continuation. With that convention it accounted for 73.44% of the total. Changing only the reference's refusals, keeping the original continuation rule and using perfect knowledge to select beneficial reversals would recover at most 34.02% of total regret. These figures address different questions. Neither measures the benefit that a model has learned to obtain.

The [sensitivity study](SENSITIVITY.md) varies all 90 stage allocations for each of three starting rules. The entry share always exceeded half. This also held after omitting any one source or any one journal group. These orderings reuse the same evidence. The [integer reconstruction](audit_cost.py) and [vectorized reconstruction](bank.py) agree on every aggregate in the action table. The analysis was exploratory. Historical counts were known when designing the development experiment.

## What a prospective interpretation would require

A later updater could inherit a more favorable default without learning anything from new cases. For that reason the [generation experiment](DESIGN.md) distinguishes the inherited formula, feedback received during its construction and the calibration records it uses at reset. [History reassignment and missing evidence](../reset-study/IDENTIFICATION.md) address different explanations for improvement. The [factorial comparison](CROSSOVER.md) isolates changes to entry and continuation by applying one stage from each of two frozen formulas. The [selection diagnostic](DIAGNOSIS.md) asks whether submitted improvements were retained. Only a separate, adequately powered evaluation on genuinely unseen material could establish a reproducible benefit.
