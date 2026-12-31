# Why precision may change between successive revisions

The fifth writing round was under way when this diagnostic was specified. No evaluation annotations or submitted programs from the remaining 150 opportunities had been read by the analyst. The [initial interruptions](TOOL_EVENTS.md) and assignment counts were known. The diagnostic covers every adjacent revision of every arm and both collections. In particular, it can distinguish several explanations for a change at the third revision. This adds no test to the [original 64 comparisons](ANALYSIS.md).

## The installed ranking

For each transition, decompose the change in precision of the installed program into the contributions from installation and from return. A refusal leaves the installed ranking unchanged. Use all observations in the denominator, including unchanged lists, missing offers and returns to rankings with equivalent lists. Also score the difference that would have resulted from installing the current offer instead of keeping the current ranking, treating an absent offer as no change. This is a one-turn contrast on that observed menu. It does not represent always installing in earlier turns.

Let D be the most recent available draft and N the installed program. On each step, the change in N is the sum of the change in D and the change in the difference N minus D. For example, lower N with higher D implies that the installed ranking fell further behind the latest draft. When D declined too, a decline in N alone cannot be attributed to a poorer decision rule. Compare that arithmetic with the observed signed contributions. The reviewer and its input menu may both change over generations.

## The controlled restart

For each rule at adjacent revisions, compare two restarts on the same offered ranking sequence. Reconstruct both complete ranking stacks, including any earlier return. Classify each scored decision in one of three groups.

1. The two ranking stacks have agreed before every choice so far. Any nonzero contribution here must be the first separation in ranking actions.
2. They have differed before and now agree immediately before the choice. The same rankings are available, although memories can differ.
3. They differ immediately before this choice. This includes two stacks that share a top item but have different predecessors.

These groups track the ranking stack only. In particular, two reviewers may have different authority histories while the ranking stacks agree. Count first-turn differences separately. That turn contributes no precision to S, F or Z, but can change the next menu. In the succession comparison it must give the same ranking for both revisions. The five-turn paths are stored before scoring.

For each group record the number of turns, changed ranking indices, changed lists and positions replaced. Then report positive and negative counts and the signed contribution to the full adjacent change. Weight within journal, then equally across journals, all 12 writers, the three proposal menus and four scored turns. For each group subtract the contribution in Z from the one in F to describe the change in L. F and Z can visit different groups. A large contribution from the third group need not reflect poorer judgment on a common set of alternatives. A change in these decompositions is descriptive and does not by itself establish causation.

## Reproduction

Before any target release run `python revision_steps.py --record-scope REVIEW` and its `--check-scope` counterpart. The new file `revision_scope.csv` contains counts and bounds. After the locked comparisons run `python revision_steps.py --record RESULTS` and `--check` to obtain `revision_effects.csv`. Each row refers to one component of a change. Each denominator refers to the full set of instances of the corresponding comparison, including zero-contribution instances. The signed components must sum to the already defined changes in [the generation means](READBACK.md). The program verifies exact integer accounting before comparing with the means. Do not alter the inference plan or condition membership on this diagnosis.
