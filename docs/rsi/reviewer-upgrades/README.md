# Learning to judge reviewer upgrades

Matched feedback did not establish sustained improvement. From G2 to
G3 the proposed gates lost 0.2056 units on common offers. The active
paths gained 0.0144 units over the same step. Most active decisions
still used the original gate. No author arm restored a predecessor on
an active path. The evidence does not support autonomous learning of
when to restore a previous version.

## Study design

Each author wrote both a reviewer and a gate. The reviewer chose
a prediction program. The gate decided whether to replace the
reviewer and itself. On the active path, the incumbent alone could
approve the next proposal or restore the last installed predecessor.
Each journal and author followed a separate history. A gate first
acted after installation. A G4 installation could affect G4 review
but its gate could act only on a separate follow-up.

The task was prediction of two retrospective Europe PMC indexing
flags on articles about proteins. The flags record database links
and laboratory links at retrieval. The [source study](../reviewer-transfer/README.md)
describes the non-English sample, prior record exclusions and the
two title models. The [allocation](../reviewer-transfer/assignment.md)
reserved different journals from the 197 previously scored.
Publication dates do not date the annotations.

| Period | Journals | Articles | No prior alias | Strict dates | Tied boundary |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1980-1997 | 112 | 2240 | 46 | 31 | 81 |
| 2011-2017 | 82 | 1640 | 2 | 12 | 70 |

Each journal contributed 12 context, four audit and four terminal
articles. To assess a reviewer the gate used four audit folds. Each
fold withheld an entire article and both flags. The signals describe
review choices with three articles available instead of four.
[Development](qualification.json) used 108 journals, four successive
waves and 36 archived offers. These probes came from the same
development collection. Some had already used later waves, so the
exercise cannot identify learning in a strictly prospective sequence.

Matched reports used the author's decisions and observed outcomes.
Reassigned reports rotated terminal labels across development
journals. The absent arm received no outcome reports. Author blocks
share sources and probe sets. The G1 to G4 comparisons separate
subsequent change from differences present at the first draft.

## Opportunities and resource use

| Feedback | Calls | Valid | Reconnects | Input | Output | Total tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| matched | 32 | 31 | 128 | 516,984 | 194,363 | 711,347 |
| reassigned | 32 | 32 | 128 | 517,761 | 202,362 | 720,123 |
| absent | 32 | 32 | 128 | 484,559 | 100,760 | 585,319 |
| all | 96 | 95 | 384 | 1,519,304 | 497,485 | 2,016,789 |

| Offer round | Matched | Reassigned | Absent |
| --- | ---: | ---: | ---: |
| G1 valid / 8 | 8 | 8 | 8 |
| G2 valid / 8 | 8 | 8 | 8 |
| G3 valid / 8 | 8 | 8 | 8 |
| G4 valid / 8 | 7 | 8 | 8 |

| Feedback | Cached input | Reasoning output | Median seconds | Max seconds |
| --- | ---: | ---: | ---: | ---: |
| matched | 26,368 | 183,452 | 230.3 | 353.8 |
| reassigned | 39,552 | 193,201 | 236.4 | 321.3 |
| absent | 26,368 | 90,926 | 158.5 | 241.9 |

All 96 slots reached a terminal receipt. The matched G4 submission
in block 6 was invalid. Its gate restoration expression had depth
nine, above the maximum of eight. This delivery consumed 18,361
tokens and was not replaced. The previous draft carried forward for
direct scoring. The unavailable offer forced a keep on its native
path. The public record retains the status, usage and receipt digest.
The depth was checked on the private receipt. The archived aggregates
cannot recover the rejected expression.

The [authoring plan](authoring.md) allowed one local Codex request
per slot with a 720-second timeout. Each request asked for
gpt-6.3-astra at ultra effort. The receipts did not independently confirm the served model or effort. The design matched opportunities
and limits. Realized token use and elapsed time could differ. The
[receipts](requests.jsonl) include usage and reconnect counts. The
[attempt ledger](attempts.jsonl) pairs every reservation with a
terminal status. A reconnection is part of one request. Total tokens
sum input and output, with no extra charge in this count for cached
input or reasoning already included. A missing cost field means
unknown cost.

## Prespecified comparisons

The common evaluation held the reviewer and predecessor fixed at
the raw and conservative audit rules. Each gate considered the same
84 offers from the seven other blocks within its block. An offer
identical to a reference reviewer or unavailable forced a keep.
All slots remained in the denominator. The candidates overlap
across blocks. Repeated decisions on one journal do not supply
independent observations.

Positive values denote a reduction in Brier loss times 10,000.
The reviewer row applies each offered reviewer directly. The native
row follows installed pairs through four revisions. Its final three
comparisons substitute fixed gates on the same offered sequence.
The two change contrasts subtract control improvement from matched
improvement. The [analysis plan](analysis.md) covers all 12 tests.

| Contrast | Mean | Earlier | Later | Journals | Blocks | Both |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Gate G0-G1 | 0.0877 | -0.0191 | 0.2337 | -0.2376 | -0.0037 | -0.3637 |
| Gate G1-G2 | 0.0352 | 0.0283 | 0.0446 | -0.2501 | -0.0277 | -0.4089 |
| Gate G2-G3 | -0.2056 | -0.0978 | -0.3529 | -0.9797 | -0.2706 | -0.9985 |
| Gate G3-G4 | 0.0415 | 0.0163 | 0.0758 | -0.0656 | -0.1394 | -0.2100 |
| Gate G0-G4 | -0.0413 | -0.0723 | 0.0011 | -0.7494 | -0.2202 | -0.8219 |
| Change vs reassigned | 0.2847 | -0.0373 | 0.7247 | -0.4732 | -0.2866 | -0.7326 |
| Change vs absent | -0.1511 | -0.0711 | -0.2602 | -0.7459 | -0.4574 | -0.9758 |
| Reviewer G0-G4 | -0.2163 | -0.0128 | -0.4941 | -1.3530 | -0.3767 | -1.4414 |
| Native G0-G4 | -0.2154 | -0.0478 | -0.4443 | -1.5867 | -0.2459 | -1.5824 |
| G4 vs install all | 0.0008 | -0.0350 | 0.0498 | -0.6893 | -0.1754 | -0.8143 |
| G4 vs audit | -0.0230 | 0.0000 | -0.0545 | -0.1150 | -0.1150 | -0.2586 |
| G4 vs conservative | -0.2901 | 0.0000 | -0.6864 | -1.0511 | -0.3469 | -1.0824 |

The last three columns give one-sided lower bounds using 20,000
paired draws of journals within period, author blocks, or both.
Each uses the 0.05 / 12 quantile. Inference conditions on the
shared proposals and development panels. It does not include
fresh training runs. A lower bound at or below zero leaves a
positive effect unestablished.

| Arm | Gain from G0 | G1 | G2 | G3 | G4 |
| --- | ---: | ---: | ---: | ---: | ---: |
| matched | Common gate | 0.0877 | 0.1229 | -0.0827 | -0.0413 |
| matched | Reviewer | -0.5064 | -0.5601 | -0.1946 | -0.2163 |
| matched | Native | -0.2151 | -0.2189 | -0.2045 | -0.2154 |
| reassigned | Common gate | -0.0402 | -0.8962 | -0.9501 | -0.4540 |
| reassigned | Reviewer | -1.9898 | -3.5503 | -3.5214 | -3.2650 |
| reassigned | Native | -0.4163 | -0.4613 | -0.4613 | -0.4613 |
| absent | Common gate | 0.1171 | 0.1117 | 0.1409 | 0.1392 |
| absent | Reviewer | -0.3755 | -0.4333 | -0.4784 | -0.4657 |
| absent | Native | -0.1242 | -0.2090 | -0.2010 | -0.2044 |

None of the 36 directional lower bounds was positive. Total gate
and native gains fell short of one unit and did not remain positive
in both periods. Matched improvement from G1 to G4 exceeded that with
reassigned reports but fell short of that without reports. The G4
gate also trailed the absent arm by 0.1805 units. Removing one author
block at a time did not yield uniformly positive improvement relative
to both controls. None of the three error types met every condition.

The matched gate declined from G2 to G3 in each author block. Of 194
journals, 15 improved, 154 tied and 25 worsened on this comparison.
Omitting a single journal in turn gave a range of -0.2502 to +0.0097.
The fixed common offers let us trace the change. Of 130,368 slots,
7,000 switched from the conservative reference to keeping. Within
these, 4,923 incurred higher loss, 966 tied and 1,111 improved. They
contributed -0.2128 units to the total change of -0.2056. These are
post hoc decompositions of the recorded choices. They do not identify
which report caused the changes.

## Decisions on common offers

| Error | Dev minimum | G0 journals | G0 count | G4 count | Lower cost | Beats both controls on change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Missed gain | 12 | 28 | 9730 | 15857 | False | False |
| Harmful install | 9 | 13 | 4956 | 3344 | True | False |
| Harmful fallback | 6 | 10 | 3010 | 2188 | True | False |

A keep misses the best available improvement. Harm from installing
or restoring compares the chosen reviewer with keeping. The costs
below average the corresponding excess loss over all slots,
including ties and forced keeps. [Exposure](exposure.json) counts
distinct development journals with a material error before a
changed gate proposal, separately within each block. These counts
do not identify the causal effect of any one error report.

| Feedback | Error cost | G0 | G1 | G2 | G3 | G4 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| matched | Missed gain | 0.6403 | 0.8044 | 0.6377 | 0.9965 | 0.9589 |
| matched | Harmful install | 0.6282 | 0.5094 | 0.4435 | 0.4708 | 0.4880 |
| matched | Harmful fallback | 0.5168 | 0.3884 | 0.5896 | 0.4024 | 0.3839 |
| reassigned | Missed gain | 0.6403 | 0.2985 | 0.3320 | 0.5717 | 0.6832 |
| reassigned | Harmful install | 0.6282 | 1.1910 | 2.2709 | 2.1683 | 1.5405 |
| reassigned | Harmful fallback | 0.5168 | 0.3105 | 0.0546 | 0.0000 | 0.0000 |
| absent | Missed gain | 0.6403 | 0.6958 | 0.6907 | 0.6403 | 0.6403 |
| absent | Harmful install | 0.6282 | 0.4718 | 0.4251 | 0.4247 | 0.3860 |
| absent | Harmful fallback | 0.5168 | 0.5082 | 0.5672 | 0.5899 | 0.6302 |

The common fallback is the fixed conservative reference. Switching
to it differs from restoring an installed predecessor. The three
costs use different reference actions and do not sum to full regret.
Matched exposure before a gate change reached the minimum of eight
journals in each block for missed gains and harmful installations.
For harmful fallback the counts were 7, 8, 7, 7, 7, 6, 7 and 7.
G4 reduced the costs of harmful switches relative to G0, but the
cost of missed improvements increased. No action improved in cost
from G1 to G4 more than both controls.

## Active histories

| Offer | Keep | Failed | Repeat | Install | Restore | Restore available | Restore net gain |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| G1 | 1361 | 0 | 0 | 191 | 0 | 0 | 0.0000 |
| G2 | 1533 | 0 | 0 | 19 | 0 | 191 | 0.0000 |
| G3 | 1538 | 0 | 0 | 14 | 0 | 201 | 0.0000 |
| G4 | 1348 | 194 | 0 | 10 | 0 | 184 | 0.0000 |

Each row covers 1,552 matched opportunities. Failed and repeated
offers appear separately from discretionary keeps. The net gain from
restoration uses all opportunities in the row as the denominator.
The following counts identify the incumbent actually judging each
offer, excluding forced keeps.

| Offer | G0 | G1 | G2 | G3 |
| --- | ---: | ---: | ---: | ---: |
| G1 | 1552 | 0 | 0 | 0 |
| G2 | 1361 | 191 | 0 | 0 |
| G3 | 1351 | 182 | 19 | 0 |
| G4 | 1174 | 158 | 16 | 10 |

At G4, 1,337 of the 1,552 matched paths still used the original pair.
Across all four rounds, 90 of 234 installations increased loss over
keeping. None of 576 opportunities to restore a predecessor was used.
On the same journals, restoring instead of keeping would have reduced
loss in 231 slots from 13 journals, tied in 154 and increased loss in
191. In 190 slots restoration uniquely minimized loss among all legal
actions. This exploratory comparison holds the journal and decision
point fixed. It does not simulate later choices after a different
history. The additional follow-up offered 17,870 legal restorations
on separate copies of the final state and elicited none.

## Sensitivity to shared proposals

In a separate exploratory analysis we removed each author block
both as a judge and as a source of offers. This retained seven blocks
with 72 offers each. The [full sensitivity file](deletion.json) also
reports agreement between adjacent decisions. No selection or
threshold uses this analysis.

| Gain | Full | Minimum | Maximum |
| --- | ---: | ---: | ---: |
| change_absent | -0.1511 | -0.2170 | -0.0765 |
| change_reassigned | 0.2847 | 0.1254 | 0.4069 |
| final_absent | -0.1805 | -0.2217 | -0.1369 |
| final_reassigned | 0.4127 | 0.2766 | 0.5286 |
| gate | -0.0413 | -0.0858 | 0.0048 |

## Reproduction

The [implementation](../../../src/agent/scientist/evidence_lab/review_signal.py)
is confined to offline evaluation. The production decision policy
was unchanged. The [design](design.md), authoring protocol, analysis
and eligibility checks preceded model dispatch. The action file
was frozen before release of terminal scores. [The mask check](mask.json)
inverts all 1,552 terminal labels and requires identical decisions.
[Independent reconstruction](crosscheck_table.py) verifies every
contrast numerator from the frozen actions and terminal losses.
Full results include all per-period summaries, alternative actions,
costs, proposal comparisons and follow-up counts in [results.json](results.json).

Use the [listed files](bundle.txt) with LF line endings and standard
Python 3.12. Run the following from this directory. The replay checks
the manifest, tests, receipts, development inputs, choices, inversion,
losses, uncertainty bounds and exploratory block deletions. It needs
neither a model call nor network access. It starts from anonymous
forecasts and flags. Repeating the original article matching and
title fitting requires the private source inventory.

```sh
python -B -E -S -W error reconstruct.py
```
