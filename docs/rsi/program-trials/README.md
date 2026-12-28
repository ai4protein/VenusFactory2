# Can a screening program correct its next upgrade decision?

Feedback changed the next action after all three kinds of error. The
resulting programs found fewer relevant papers overall than the same
procedure with error feedback disabled. Across autonomous steps two to four,
the mean audit difference was -0.00459 hits per two reads (paired 95%
interval -0.00946 to -0.00049). On the
last pair alone it was +0.00014 (0.00000 to 0.00035), with changes on
only two of 117 paths. The [development screen](PROTOCOL.md) passed
the two exposure requirements and failed both performance requirements.
It provides no basis for advancing this mechanism to a new model campaign.

## Program decisions and evidence

We reused the three aligned chains of four local Codex submissions from
the [earlier study](../selective-review/README.md), together with its
public numerical training support records for the [BioCreative VI](https://aclanthology.org/W17-2321/)
literature screening task. An expert judgment concerns the relevance
of an article for curation. No biological effect or intervention was
evaluated. This study used 2,496 training articles, left 64 aside and
used no previous test articles for scoring. No new language model
requests or tokens were required. The [earlier experiment](../selective-review/README.md)
accounts for the original calls, including failed submissions. No
development result here is independent confirmation.

Each program determines the selection of readings, the proposed change
to a ranking and whether to use that change. Within each triplet of
eight-paper pools, the program reads two articles to propose a ranking
and two more to check it. The ranking retained after this check selects
two from the last pool. We integrate over all 784 possible pairs of
draws in the first two pools. V/3 is the expected number of relevant
articles per two reads over all six positions. T measures hits on the
last two positions. Two implementations agree exactly over all
1,576 distinct program and triplet combinations in the primary screen.

One level above this process, the [controller](../../../src/agent/scientist/evidence_lab/program_history.py)
decides whether to install an entire program, keep its current program
or return to its immediate predecessor. It bases this choice on the
pilot triplet. A separate audit triplet assesses each available option. The
pilot and audit each use three fresh pools of eight articles.
The complete offline evaluator has access to all 48 labels per decision
step, shared across counterfactual comparisons. Each policy draw receives
only the selected labels. Installing a new version changes the program
used in later trials. A return restores the previous executable program.

An error is a switch that loses to keeping the incumbent on the audit,
or a refusal despite an available better choice. A beneficial switch
may still miss a better option. For a mistake we retain the full
comparison and the margin of loss. We test two uses of this evidence
at the next step. The generator can incorporate an expression from
the better alternative into the next donor. The approval rule can
adjust scores according to which expressions the available programs
share with the better or worse option. Only the latest completed
decision enters these two responses directly. The stack preserves the
consequences of earlier decisions. The outer algorithm is fixed.

We formed 13 disjoint blocks of four steps, each with its own pilot and
audit documents, and used three donor lines per block. The sequence is
a simulation, not a publication timeline. Means average over lines
within blocks. The [100 paired summaries](summary.json) include
block estimates, line means and marginal intervals from 20,000 resamples
of the 13 blocks. Intervals are descriptive, conditional on this corpus,
assignment and set of programs. Repeated paths do not add independent
blocks. Conditional expectations remove sampling variation within
a triplet but do not remove uncertainty across articles.

## Matched comparisons after a known decision

To create a genuine predecessor, we first installed earlier donors in
order. At step two or three we then assigned each possible action in its
own branch. We compared responses at the next step from the identical
resulting stack. Each row below covers 78 assigned paths. The number
of blocks with an error appears in parentheses. The performance differences
include paths without errors. Positive values favor using the feedback.

| Prior action | Errors (blocks) | Next action changed | Next program changed | Both responses versus neither, V/3 (95% interval) | Difference in T |
|---|---:|---:|---:|---:|---:|
| Hold | 51 (13) | 11 | 24 | -0.00424 (-0.01285, 0.00103) | 0 |
| Accept | 37 (12) | 15 | 16 | +0.00141 (-0.00116, 0.00375) | 0 |
| Roll back | 48 (13) | 13 | 38 | -0.00025 (-0.00672, 0.00644) | -0.00023 |

Action changes following mistakes occurred in six, eight and seven
blocks, respectively. Of 78 assigned returns, 30 benefited over holding,
spanning all 13 blocks. These assigned actions measure responsiveness.
Their frequency cannot estimate how often the autonomous controller
would choose an action.

| Prior action | Generation alone | Approval alone | Interaction | Aligned minus next-block feedback |
|---|---:|---:|---:|---:|
| Hold | -0.00146 | +0.00018 | -0.00296 | -0.00392 |
| Accept | +0.00104 | +0.00078 | -0.00041 | +0.00046 |
| Roll back | +0.00016 | +0.00114 | -0.00155 | -0.00218 |

The first two columns are changes in V/3 from neither response.
The interaction is the remaining change when both operate together.
The last column replaces the preceding audit with the next block's
audit for the same programs and assigned action, keeping the new task
unchanged. Averaging across all 12 circular reassignments gave -0.00355,
+0.00131 and -0.00077, respectively. The reassigned comparisons couple
blocks. None of the three next-step effects against the unaltered donor
and approval rule had an interval excluding zero.

Across actions the combined advantage changed from -0.00220 at step
three to +0.00015 at step four. The difference was +0.00236
(-0.00488 to 0.01028). The overlapping comparisons and the absence of
consistent benefit across actions preclude a claim of accelerating
improvement.

## Autonomous trajectories

These comparisons start with no predecessor. Each procedure forms
its own history over four steps. The scores below concern steps two
through four, the steps with access to an earlier decision.

| Procedure | V/3 | T |
|---|---:|---:|
| Unmodified donor, raw pilot score | 0.98504 | 1.17965 |
| Generation response alone | 0.98289 | 1.17971 |
| Approval response alone | 0.98428 | 1.17973 |
| Both responses | 0.98045 | 1.17979 |
| Both, return disabled | 0.98440 | 1.18079 |
| Always keep the initial program | 0.95827 | 1.17969 |
| Always install an eligible offer | 0.98349 | 1.18150 |
| Direct joint linear ranking | 1.23932 | 1.17949 |
| Direct abstract word ranking | 1.25641 | 1.15385 |

Always returning when possible coincides with always holding because
this policy never installs an initial successor. For the two responses
together, the gain over keeping the initial program was 0.02218
(0.01554 to 0.02899), but the comparison against the same donor
sequence without either response was unfavorable on all three lines.
The direct joint linear ranking exceeded the combined procedure by
0.25886 (0.20436 to 0.31729). Direct ranking uses all six reading
positions for the existing ranking.

| Step | Hold | Accept | Return | Wrong hold / acceptance / return |
|---|---:|---:|---:|---:|
| 1 | 6 | 33 | 0 | 5 / 6 / 0 |
| 2 | 20 | 19 | 0 | 8 / 7 / 0 |
| 3 | 13 | 6 | 20 | 3 / 2 / 11 |
| 4 | 9 | 19 | 11 | 2 / 5 / 5 |

There were 97 opportunities to return with both responses enabled.
Of the 31 returns, 15 helped and 16 hurt. Before the last step, harmful
holds, acceptances and returns occurred in eight, ten and six blocks,
respectively. Eleven harmful returns could inform the next decision.
This addresses the lack of follow-up in the earlier design. The
benefit of using that feedback remains unproven.

## Where the mechanism failed

**The intended interpolation rarely ran.** The [case audit](case_audit.py)
found 42 autonomous revisions spanning 46 changed expressions. Every
proposed mixture exceeded the depth limit and 33 also exceeded the
node limit. The fallback replaced the whole expression with one from
the better program on the preceding audit. There were 38 sampler
replacements, four editor replacements and four inner gate replacements.
Seventeen of the 42 revised programs entered the stack. In the matched
branches only one of 143 changed expressions used the intended mixture.
The autonomous results therefore evaluate component replacement and a
margin-dependent vote correction. They do not establish the performance
of continuous interpolation.

**An increase in total yield can conceal a terminal loss.** In the
234 matched comparisons, 78 executed programs and 75 total yields
changed. Only one terminal yield changed. In zero-based block 1,
line 0, step three after an assigned rollback, either response alone
kept the incumbent. Together they changed the candidate's pilot score
from 0.68611 to 0.71115 and its final vote to 0.72331. The vote for
holding fell from 0.75000 to 0.71350. Accepting the candidate increased
first-pair hits by 0.11029 with no change for the second pair. Terminal
yield fell from 2 to 1.98220. This case gained in V despite losing in T.

**Returns account for most of the third-step decline on common articles.**
Each step used different documents in the primary analysis. In a
[post hoc comparison](DIAGNOSTIC.md), we froze the selected programs
and rescored every step on all 48 audit triplets from the other 12
blocks. Each source block faced the same comparison set at every step.
The combined procedure scored 0.99274, 1.00083, 0.99089 and 0.99283
in V/3. At step three 16 of 20 returns lost to keeping the displaced
program on these other blocks. Their contribution to the mean change
over all 39 paths was -0.00953 of -0.00994. The six acceptances
contributed -0.00041 and holding contributed zero.

With the stack fixed, removing both responses for that step left 15
of the 20 returns unchanged, including 12 of the 16 that lost on the
other blocks. Removing only the vote correction on the repaired menu
changed six returns. These [local comparisons](step_change.py) hold
earlier decisions fixed and do not attribute the entire decline to
feedback. The decision table scores each return against holding on its
original audit. This diagnostic compares the same two programs on
other blocks. Multiple paths share those blocks.

**Even perfect selection from this bank leaves a large gap.** We gave
an oracle all 46 realized programs, including those from other paths,
and used each triplet's own outcomes to select the highest V. Across
all 52 audits it averaged 1.02622 per pair. Direct joint ranking
averaged 1.29487. The oracle won five, tied one and lost 46 comparisons.
Its mean shortfalls on the first two pairs were 0.31008 and 0.50059,
while its terminal gain was 0.00472. This is an optimistic bound for
selection among the observed programs on V. It sets no bound on
new procedures or on maximizing T alone. It also uses a different
denominator from the primary comparison over steps two through four.

## Reproduction

Use Python 3.12 or later and the relative paths in [bundle.txt](bundle.txt).
Run these commands from the program-trials directory. No services or
model credentials are needed.

```text
python -B -E -S -W error -m unittest discover
python -B -E -S -W error evaluate.py
python -B -E -S -W error cross.py
python -B -E -S -W error case_audit.py
python -B -E -S -W error step_change.py
```

The main replay ends with
`dd8d9b3291f7a92671c956f3bc1894d6d29d42087aa4d5b04ba4138693936e59`.
It checks all 5,109 records including controls, the 14,043 eligible
menu slots, 1,235,584 exact draw paths and 168,516 nominal reading
positions. These counts include repeated and counterfactual computations.
The [screen lock](screen.lock) records the program and data commitments.
The [independent evaluator](oracle.py), [path audit](verify_paths.py)
and [criterion checks](check_screen.py) verify separate levels of the
calculation. No saved model response is needed beyond the public
expressions. The additional [common-panel comparison](cross.json)
scores 2,392 program and audit combinations and ends with
`60fd0a5d0587169ca941c112f5ea754be6572b1d817575be15a4d0e39d55957e`.

For an offline integration, create a History from a validated program
and a block number. Call offer with the next donor and pass the ordered
menu and its [triplet expectations](../../../src/agent/scientist/evidence_lab/program_value.py)
as a pilot Batch to decide. Use the returned choice before providing
a separate audit Batch to close. Only the returned History contains the
new evidence. Indices start at zero and advance by one per triplet.
The caller ensures that different indices denote disjoint documents.
Assigned actions and reassignment are experimental controls. The
interface has no online side effects and selects no production settings.
