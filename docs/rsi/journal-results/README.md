# Does feedback improve how a literature agent learns?

Adapted drafts made most of their gains in the first revision. Feedback during adaptation improved performance at the last revision, but that benefit changed little over the next three revisions. We found no consistent advantage from giving writers feedback about their own past decisions. The policy controlling the next upgrade also fell short of the prespecified criteria for sustained improvement.

## Design

The task was to recover a paper's title from its indexed subject headings among 12 titles. The [sample](../journal-generalization/SAMPLE.md) contained 6,144 previously unassigned articles from 256 journals in a historical protein literature corpus. All journals appeared in an earlier roster. We used 24 journals for adaptation and 232 for evaluation. Each evaluation journal supplied four held-out queries, giving 928 in total. All versions faced the same held-out queries. Results measure bibliographic retrieval within this corpus.

Eight writer blocks each supplied three histories of four attempted revisions to a common starting program. Writers saw feedback on their own decisions, feedback reassigned from another history, or no outcome feedback. We applied the [original submissions](../journal-generalization/ORIGIN.md) to the new articles without further model calls. The 96 requests had equal opportunities and time limits. Actual token use varied across conditions and totaled 2,782,774. Four invalid responses consumed their slots, all at generation 4. Each direct comparison carried forward the last valid draft. A missing offer could not displace an incumbent.

Each draft determines how to group earlier comparisons, assign credit and weights, choose a retrieval method and assess a proposed upgrade. Three adaptation conditions applied to each writing history measure the effect of information supplied **after** writing. We also compared approval rules on common choices and followed a separate sequence in which the incumbent could accept a proposal, keep control or restore its predecessor. The incumbent's approval rule governs the next decision. A newly installed rule can influence retrieval immediately and judge a later proposal only if one is offered.

## Drafts, adaptation and control

Mean reciprocal rank is higher for better retrieval. The table shows the matched writing condition. Adaptation used four batches of six journals each. The benefit is the paired difference between adaptation with aligned feedback and no adaptation. The active program includes the effects of prior approvals. See [all histories and fixed controls](trajectories.csv).

| Generation | Adapted draft | No adaptation | Reassigned adaptation | Benefit | Approval on common choices | Active program |
|---|---:|---:|---:|---:|---:|---:|
| G0 | 0.890169 | 0.884068 | 0.890101 | 0.006101 | 0.888763 | 0.890169 |
| G1 | 0.893936 | 0.885818 | 0.893738 | 0.008119 | 0.889098 | 0.891253 |
| G2 | 0.893952 | 0.885883 | 0.893576 | 0.008069 | 0.889071 | 0.891529 |
| G3 | 0.893908 | 0.885885 | 0.893752 | 0.008023 | 0.889053 | 0.892246 |
| G4 | 0.894037 | 0.885833 | 0.893788 | 0.008203 | 0.889054 | 0.892680 |

The G0 to G1 change accounts for 97.4% of the net G0 to G4 increase in the adapted draft. From G1 to G4, the estimated change in the benefit of adaptation was 0.000085. Its unadjusted 95% interval from joint resampling of journals and writer blocks was −0.000286 to 0.000442. At G4 the benefit itself was 0.008203, but the difference between aligned and reassigned adaptation was only 0.000249 (−0.000593 to 0.001104). The comparisons address different questions. Access to a history can help even when we cannot resolve an effect of assigning outcomes to the correct history.

With aligned adaptation held fixed, G4 drafts written with matched feedback exceeded those written with reassigned feedback by 0.000041 (−0.000261 to 0.000349) and those written without feedback by 0.000053 (−0.000341 to 0.000452). The G4 active program scored 0.001356 below the policy that accepted every eligible proposal (−0.002972 to 0.000192). The simple selector based on mean adaptation performance exceeded the adapted draft by 0.001362 (0.000287 to 0.002437, with the sign reversed from the recorded comparison). These intervals describe individual estimates. They do not account for the full family of contrasts.

Six of [53 prespecified comparisons](effects.csv) met all directional checks across journals and writer blocks. Only the final benefit of adaptation reached the required 0.005 among the five comparisons with a minimum effect. The [joint criterion](../journal-generalization/ANALYSIS.md) was not met. No fifth offer was made, so we cannot test the approval function of a newly installed G4 program on its next offer.

## What changed at G3?

The adapted draft declined by 0.000043 (−0.000393 to 0.000265) from G2 to G3. The active program improved by 0.000717 (−0.000107 to 0.001649) over the same step. Both intervals include zero. The data do not establish a general decline at the third generation.

- **Draft revisions.** Of 1,856 journal and writer combinations, 1,069 retained identical selections and another 344 changed selections without changing held value. Gains in 212 combinations contributed 0.000638 to the overall mean. Losses in 231 contributed −0.000682. Four writer blocks improved and four declined. See [selection changes](switches.csv) and [the decomposition](third_generation.csv).
- **Decisions.** Among 1,645 retentions, 199 installations and 12 restorations, respectively 500, 51 and 6 fell short of the best legal option. Of the installations, 44 harmed performance relative to retaining the incumbent. Of the restorations, 6 did. These comparisons use the same history up to that decision. A missed best option and a loss relative to retention are distinct events. See [action counts](gate_account.csv).
- **Information available to the decision rule.** In 401 of the 557 decisions below the best legal option, all options had the same visible audit gain. In 345 of those 401 cases all eight underlying retrieval methods tied on the audit question. In 129 further cases, no audit maximizer was a held-out optimum. The remaining 27 comprised 9 partial ties and 18 choices outside the audit winners when one such winner was optimal. See the [definitions](DECISIONS.md) and [results by incumbent](authority.csv).
- **Reusing earlier questions.** Pooling past audit questions at the observed decision points changed 78 choices at G3. It improved 28 and worsened 28 relative to the incumbent's decision, with a mean difference of 0.000047. At G4 the difference was −0.000089, with 24 gains and 43 losses. The [analysis](RESOLUTION.md) used extra evaluations and kept future histories fixed. The [results](resolution.csv) cannot establish the effect of deploying this alternative.

The information analysis was exploratory. A flat audit signal can limit discrimination even when better decisions were possible in hindsight. Evidence for sustained improvement would require an independently evaluated change to how the agent learns from previous errors, with prospective decisions and the full downstream effects of those decisions.

## Reproduction and scope

[Validation and commands](VALIDATION.md) · [Interpretation and limitations](REVIEW.md) · [Pre-outcome bounds](DISTINGUISHABILITY.md) · [Designated subsets](subsets.csv)

Courtesy of the U.S. National Library of Medicine. These historical indexing records may differ from current records. No endorsement is implied.
