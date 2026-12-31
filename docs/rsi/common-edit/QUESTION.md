# Can a later editor improve the same starting program more?

## Why restart the editor?

An agent can become better at selecting a submission without becoming better at proposing a change. The [paired review design](../curation-adaptation/STUDY.md) compares decision functions on common offers. This follow-up asks whether a change in the procedure for preparing revision evidence can produce better new edits from identical starting code. The procedure under test consists of a learned selector of worked examples and a common writer. It does not change the language model's weights.

This question was recorded while the earlier writing series was in progress. No performance on either of its assessments was available. Use every eligible writing block regardless of success. Conserve all failed assignments. There is no choice of a best checkpoint or of a successful arm to carry forward. The earlier outcome cannot decide whether this test runs.

[Chen, Zhu and Zheng](https://arxiv.org/html/2610.27610v1) identified only four of 26 studies claiming improved procedures that reported same-start, matched-budget comparisons. [Surina and colleagues](https://arxiv.org/html/2612.06167v1) evaluated early and late editors using the same target code and history. Their editing gains varied even when validation performance had improved. We apply the common-start idea to a narrower question about which historical decisions to show an editor. We separately measure the quality of the new submission and the consequences of accepting, declining or withdrawing a submission.

## Intended intervention

Use the 12 writing blocks of the [original plan](../curation-adaptation/writers.lock). Within a block, restore the same program, observations, legal history and pool of possible examples. One numerical function chooses which worked examples to include in the next prompt. Keep the writer, input and output limits, number of examples, two editing opportunities and evaluation fixed. The function alone varies at the first call. The program returned at that call can change both its task behavior and the function that prepares examples for the second revision. No prewritten menu supplies these two revisions.

Compare the common first-generation selector with every subsequent generation from the matched history, the final selectors from displaced and withheld histories, the original selector and a fixed policy prioritizing the largest missed gains and losses. This gives nine starting conditions, 12 blocks and at most 216 assigned opportunities in two rounds. A missing selector carries the last valid function, including the initial default. A missing new edit contributes no offer. Keep every block and the three initial delivery failures. Compare the six blocks exposed to the original client settings with the other six. Use the same restricted local client for every fresh writing arm. Never retry an assigned slot or substitute a provider.

A later selector changes which evidence the writer sees. This is an intervention on access to the common pool of historical evidence. An observed gain could arise from selection alone. No comparison here identifies a change in the writer's intrinsic ability at an identical prompt. A second edit introduces dependence on the first and tests the propagated effect. Reruns of a deterministic scorer cannot substitute for independent language model draws.

## Questions and limits

The tasks are two bibliographic decisions about words in a protein paper's abstract. The first prioritizes positions that recur in keywords supplied by the publisher. The second asks whether this procedure transfers to positions that recur in the title of an article from a different journal pool. These labels refer to exact word overlap. They do not validate scientific claims, identify effects on proteins or measure the quality of a biomedical intervention. Only numerical word features and retrospective decision statistics are eligible for prompts.

First establish capacity without examining any annotation yield or running a writer. Require disjoint article identities, a minimum number of journal groups, sufficient variation among the selectors' actual choices and adequate decision opportunities in training. If a condition fails, retain the failure and do not spend the writing budget for this design. A new attempt would need its own plan and distinct source material.

Before revealing feedback fix the development criteria. Before any newly requested edit fix the exact message, all comparisons, funding of both rounds, analysis of failures, statistical thresholds, code for the separate reader and rules for opening the assessment. Do not add training material in response to noisy comparisons. Keep the assessments closed until every editing opportunity, evidence choice, ranking and review has been recorded and reproduced. No part of this evaluation can affect production policy.
