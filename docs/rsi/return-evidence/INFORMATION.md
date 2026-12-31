# How much of the history contrast depends on delayed scores?

The [primary analysis](../common-edit/OUTCOMES.md) compares the reviewer on common menus with and without history. Its intervention removes several inputs together. A count of earlier checks becomes zero, stored values no longer change, and the reviewer loses the differences between delayed scores. A program can therefore respond to the history intervention even if delayed scores never differ.

This supplementary analysis separates these effects. We specified it during the first writing round, when delivery counts and costs were known. We used the [feature definitions](../../../src/agent/scientist/evidence_lab/review_authority.py) and the [earlier findings](../curation-adaptation/RESULTS.md). We had not examined these writers' programs or opened assessment observations or targets. The analysis adds no success criterion or model call. All [120 primary contrasts](SCORING.md), required groups and thresholds are unchanged. A stopped writing study supplies no estimate.

## Keep the comparison fixed

Use the two submitted reviewers in each of the nine conditions, with the existing rule for missing responses. For every block and article pair use the same five factual menus as the primary judgment comparison. A hypothetical vote cannot alter these menus. The factual reviewer may itself have used history to create them. We measure the incremental value of revealing delayed differences to the hypothetical reviewer, conditional on these alternatives. No inference about an entire trajectory with feedback removed follows from this comparison.

The reviewer can use a delayed score difference in two ways. First, before a choice, it can compare the current alternatives on earlier checks. The mean difference and fractions of earlier wins and losses are `x`, `h` and `d`. The count input `q` is 250 times the number of earlier checks. At turn t it equals 250(t − 1), so time is also available from the unchanged turn input. Second, after choosing, the program updates its own two memory values using the delayed scores for that choice and the features it actually saw. Differences, their signs, an error indicator and advantage enter through `y`, `l`, `e` and `j`. An update may still use immediate observations, prior memory and the chosen action when these four inputs are zero.

Each replay starts with zero memory. Tying earlier scores assigns the score of keeping to each legal option on each earlier delayed check. Tying the outcome for an update does the same on the delayed check after the present action. Preserve missing options. A tied update uses the hypothetical choice for that replay, including its chosen indicator. It executes the submitted formula. Disabling an update instead leaves both memory values at zero. Every replay keeps the original immediate evidence, fitting priors, overlap, turn, alternatives and tie order. Only the next or later vote can reflect an update.

| Replay | Earlier scores supplied to the decision and update | After the choice |
| --- | --- | --- |
| Z | Absent, count zero | No update |
| C | Tied, count retained | No update |
| M | Tied, count retained | Update with tied outcomes |
| P | Observed, count retained | Update with tied outcomes |
| U | Tied, count retained | Update with observed outcomes |
| J | Observed, count retained | Update with observed outcomes |

## Decomposition

Use each letter for the mean precision of the selected lists on the second article. The full history contrast is the sum of three differences.

- C − Z measures the effect of retaining the count on otherwise empty history. It can change a computation without conveying new information about elapsed time.
- M − C measures the additional effect of allowing the state to change without explicit differences in delayed outcomes.
- J − M measures the effect of providing the observed differences through both routes.

To divide the last difference between its two routes, average the contributions under both possible orders of revealing them. The contribution of comparisons on earlier checks is ((P − M) + (J − U)) / 2. The contribution through the new outcome in the update is ((U − M) + (J − P)) / 2. Report the interaction J − P − U + M separately. The two contributions already sum to J − M. Both include any later consequences for the internal state. Neither represents an intrinsic property of a single program component.

Use all assigned article pairs, with the original journal and writer weights. Retain the author restriction separately. Report both edits and both reference types, including the contrast between the paired fifth-generation and shared first-generation selectors at edit two. Report differences for each block to preserve variation between writers. Do not choose an ordering, subset or decomposition according to the sign of an effect. These descriptive estimates cannot replace the primary joint tests.

For the comparison from M to J also count decisions that changed, increased or reduced the hit count, corrected an error or introduced one. Tabulate transitions among the five [decision classes](SIGNAL.md). Each repeated decision has equal weight for these counts. Mean precision uses journal weights. Report all five turns, including the first, which must have identical votes under all six settings. A vote between two equally scoring actions may still change. The best action and the available alternatives must be the same for all settings.

## Order of verification

After both editing rounds are verified and the primary choices have been replayed, reconstruct all six settings twice without opening the target matches. Require the same five decisions under the two numerical implementations for every setting, and exact agreement of J and Z with the sealed primary choices. Preserve a private numerical record of the votes and its public fingerprint before grading. No article text, reference word, publication identifier or interaction with a provider is needed.

After primary scoring, reconstruct each precision and transition from the votes. Verify both endpoint means against J and Z from the primary analysis. Check the additive identities for each block as well as the average. Verify both margins of each M to J transition table, the common rates of available actions and the unchanged first turn. Preserve failed checks. If a supplementary check fails, do not substitute a different definition of the intervention or change a primary decision.
