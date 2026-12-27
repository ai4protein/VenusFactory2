# Can Scientist improve how it learns from a trial?

Under the registered zero gain for missing submissions, inherited proposals lost ground early and recovered later. Mean benefit in generation five remained below generation one in both development panels. When the same inherited formulas were fitted again, mean benefit with linked outcomes was lower than with reassigned outcomes at every generation in both panels. These observations do not establish sustained self-improvement.

## What changed

The underlying task was to predict whether an assigned subject heading would be prominent in the indexing of protein literature. An earlier [study](../venue-editor/README.md) recorded the Brier loss reductions associated with candidate changes to those predictions. We reused only its development observations. Each of 235 historical proposals was evaluated across 60 groups of six journals. These 14,100 combinations share both proposals and journals. Nine earlier failed attempts remain in the [registration](registration.json). The original proposal authors could see some development material.

There are two decisions at each of two levels.

* Within the historical task, an updater revises how a starting rule chooses whether to try a proposal and whether to keep it. A refusal earns zero, a withdrawal earns the trial gain B, and retention earns B + C with the subsequent gain C. The decision to try precedes observing B. The decision to continue precedes observing C. The model supplies four restricted arithmetic expressions for the weights and corrections at these two stages. [Trial costs](HISTORICAL.md) show why classifying mistakes from C alone is insufficient.
* Between generations, a fixed supervisor compares an offered updater with the current one on four fresh development groups. A positive combined difference in the first two permits a trial. A nonpositive cumulative difference through the third withdraws it. The fourth group is reserved for audit. A refusal, withdrawal or missing offer leaves the incumbent unchanged. The supervisor itself never learns in this experiment.

The [protocol](PROTOCOL.md), [execution design](DESIGN.md), [template](instruction.txt) and evaluation sources were committed before delivery. The local [registration](registration.json) binds these files. A [seal](sealed.json) links the allocation, installations and receipt digests before evaluation. These are local ordering records. The sample is historical, and there is no external timestamp certification.

## Comparison

Each of four paths has its own first delivery, shared across the three conditions within that path. Subsequent calls either inherit the installed updater, inherit with reassigned prompt outcomes, or restart from a fixed signed correction with the same linked summaries. The four paths share their historical evidence. A second draw at generation five repeats the inherited and restart prompts on each path without replacing failures. The two panels use different journal groups but share the generation process, reset fits and historical proposals.

For evaluation, apply each submitted or installed updater to three common starting rules. Average two-period gains in Brier basis points (one unit is a reduction of 0.0001 in Brier loss). U measures gain over the starting rule with linked feedback. D subtracts gain under reassignment of terminal observations within proposing source and starting action **in the reset fit**. This contrasts the same formula under different evidence. Reassignment in the generation prompt instead affects what formula is offered. All evaluated formulas left starting actions unchanged with empty feedback.

| Inherited trajectory | G1 | G2 | G3 | G4 | G5 |
|---|---:|---:|---:|---:|---:|
| Submitted U, panel 1 | 0.195852 | 0.210632 | 0.146365 | 0.201021 | 0.193534 |
| Submitted U, panel 2 | 0.074998 | 0.066251 | 0.045783 | 0.056620 | 0.052846 |
| Installed U, panel 1 | 0.147017 | 0.210632 | 0.210632 | 0.237959 | 0.237959 |
| Installed U, panel 2 | 0.069684 | 0.066251 | 0.066251 | 0.069420 | 0.069420 |
| Submitted D, panel 1 | −0.027380 | −0.015760 | −0.023656 | −0.009443 | −0.017792 |
| Submitted D, panel 2 | −0.006545 | −0.005438 | −0.006023 | −0.014405 | −0.010490 |

The matched comparison against restart is the difference between the two arms' changes in submitted U. From G1 to G3 this difference was −0.03812 and −0.01766 in the two panels. From G3 to G5 it was +0.13343 and +0.02761. Crediting a missing response with its input updater changes the early contrasts to +0.02590 and +0.00263 and the second panel’s late contrast to −0.00732. With that substitution, G5 minus G1 for inherited proposals is +0.07425 and −0.00134. This sensitivity analysis keeps the actual descendants fixed. The two generation intervals share G3. In the separate G5 draws, inherited minus restart was +0.01025 and −0.00687. Only one of four pairs delivered both extra draws.

## What drove the decline

Between G2 and G3, the mean submitted U fell by 0.06427 and 0.02047. One inherited call timed out. Assigning zero benefit to this slot after a successful G2 contributed 99.61% and 99.14% of the respective decreases. The other three paths changed by −0.00034 and −0.00024 on average, with two increases and one decrease. The supervisor declined all three offers. All four installed rules stayed unchanged. This accounting cannot recover the missing proposal or identify the cause of the timeout.

Across the inherited line the supervisor accepted nine offers, rejected eight and received no proposal three times. Four of the nine accepted changes lost value relative to the incumbent on the second reset panel. Seven of the eight refusals would have improved on the incumbent on panel one and six on panel two. These comparisons reuse the development material. Transfer to another panel and regret at installation are separate outcomes. The only withdrawal occurred under reassigned prompts. There are too few withdrawals to infer that the supervisor recognizes a harmful change.

[Crossing](CROSSOVER.md) the two decision stages helps localize changes on the same observations. In the second panel, altering admission alone between G3 and G5 increased installed U by 0.00579, altering continuation alone decreased it by 0.00259, and the interaction was −0.00003. The net change was +0.00317. These exploratory substitutions cannot establish what a different lineage would have generated.

## Execution and audit

| Generation | Physical requests | Timeouts | Known input + output tokens |
|---|---:|---:|---:|
| G1 | 4 | 0 | 83,342 |
| G2 | 12 | 0 | 276,331 |
| G3 | 12 | 1 | 262,596 |
| G4 | 12 | 2 | 242,978 |
| G5 including extra draws | 20 | 8 | 295,451 |
| Total | 60 | 11 | 1,160,698 |

The desktop CLI requested `gpt-6.3-astra` with `ultra` effort, up to four concurrent sessions, 360 seconds per request and an 8,000-character response check. Each assigned call had one opportunity. The 68 attributed positions share the four first-generation deliveries. Of 60 physical requests, 49 yielded distinct valid formulas. All recorded four reconnect notices and an HTTPS retry. No receipt identified the actual model or monetary cost. The total includes 823,757 input and 336,941 output tokens. Cached input (117,504) and reasoning output (321,093) are subsets. Token counts for the eleven timeouts are unknown. Matched opportunities do not guarantee equal realized expenditure.

The [ledger](ledger.json) records all generations, formula trees, failures and usage. [Results](results.json) retain the controls, arms, paths and starting rules. Additional outputs cover [installation and transfer](diagnosis.json), [failed deliveries](failure_bounds.json), [crossed stages](crossover.json) and [order sensitivity](stability.json). See [validation](VALIDATION.md) and [limits of the missing-slot analysis](FAILURES.md).

## Offline reproduction

From the repository root, run `python -B docs/rsi/action-credit/pack.py trial.zip` using a new filename. Extract it and run `python -B replay.py` there with Python 3.14 and NumPy 2.5.5. The driver checks the manifest, runs tests and replays the recorded formulas without model calls. The original collection entry points require private receipts. Use the offline driver for this release.

The numerical replay rebuilds each input from the public template and history, compares its digest with the [commitments](commitments.json), and checks the wave order, votes, accounting and results. The private audit additionally compares the original responses with the retained formulas. A reader without the private receipts cannot independently verify that extraction or establish the provider identity. Session transcripts and article records are excluded.

The [scope survey](SCOPE_RESULTS.md) and [linkage checks](LINKAGE.md) concern availability only. No survey article can be reused as a new test. The [previously closed assessment](../reset-study/README.md) remains closed. Evidence of improvement would require independent samples, an adaptive supervisor compared with fixed supervision on the same offers, and a separate test of what later descendants can improve given the same starting point and budget.
