# Does the value of a ranking change justify a comparison?

Allowing a learner to trade a reading position for information changed
which papers it read. We found no consistent improvement in later
decisions. In one development task, the learner collected seven more
relevant papers than a control during continued use. All seven came from
the immediate effect of substituting comparisons for ordinary reading.
When assessed with the same starting ranker, the last checkpoint gained
one terminal hit in that task and lost one in the other. Reassigning
earlier outcomes within a history outperformed the original pairing in
both tasks.

## The decision and its cost

The [learner](../../../src/agent/scientist/evidence_lab/ranking_duel.py)
has two reading positions for eight articles. It keeps the first pick of
a joint linear ranking and can revise the second. In ordinary use it reads
both picks. To check a disputed decision it instead reads the two competing
second picks. Their difference in relevance measures the value of the
chosen list relative to one alternative, since the first pick is common.
A comparison costs the opportunity to read that first pick. Unread labels
are unavailable to the learner.

Before each decision the learner proposes six ranking weights using the
most recent pair of readings. Earlier comparisons with a similar preceding
observation receive twice the weight of the others. A separate vote uses
past advantages of switching, with greater weight on similar vote margins
by sign and similar agreement across the six ranks. The learner can keep
the incumbent, install the proposal or restore its actual predecessor.
When the vote is close it spends both positions on the disagreement.
The [protocol](PROTOCOL.md) defines the fixed learning rules and controls.
The learned parameters change the proposals and the votes. No code rewrites
these learning rules during the experiment.

We used previously analyzed numerical data. In [Calendar](../reading-edits/README.md)
a hit means that the article appeared in the DrugProt annotation index.
Eight journal streams span five publication windows. In [Blocks](../selective-review/README.md)
a hit means that the article met a BioCreative VI screening judgment.
We formed eight artificial streams from the training support partition
alone. Each task has its own label definition, feature fit and order.
Only Calendar reflects publication time. The tasks contain 346 and 320
pools respectively, totaling 5,328 article positions. This is an offline
development study. No new model calls, model tokens or labels were used.

## Does the same starting ranker improve more with experience?

Checkpoints G0 through G4 store zero through four windows of earlier
comparisons. Each checkpoint starts the fifth window at the joint ranker
with an empty immediate observation. It can change versions and use the
last two readings, but cannot learn additional history parameters during
this challenge. In each consecutive pair of pools, the first permits a
comparison and the second measures application. The paid count includes
both pools and eight unpaired final pools in Calendar. Terminal counts
use only second pools. There are two reading positions per pool.

| Task and outcome | Pools | G0 | G1 | G2 | G3 | G4 | G4 minus G0 per two reads (95% interval) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Calendar paid | 136 | 212 | 211 | 210 | 210 | 210 | -0.01471 (-0.03676, 0.01471) |
| Calendar terminal | 64 | 106 | 105 | 104 | 104 | 105 | -0.01563 (-0.06250, 0.03125) |
| Blocks paid | 128 | 169 | 168 | 171 | 172 | 172 | +0.02344 (-0.02344, 0.06250) |
| Blocks terminal | 64 | 83 | 83 | 85 | 84 | 84 | +0.01563 (0.00000, 0.04688) |

For terminal yield, the mean of G3 and G4 equaled the mean of G1 and G2
in each task. There was no evidence here of improving the rate of
improvement. The single extra terminal hit in Blocks disappeared on
removing stream 1 (zero-based). Each marginal interval resamples the
eight streams of its own task 20,000 times with all comparisons paired.
These are descriptive intervals conditional on the development panels.
Repeated decisions do not increase the number of independent streams.

| G4 procedure | Calendar paid | Calendar terminal | Blocks paid | Blocks terminal |
|---|---:|---:|---:|---:|
| Both learned components | 210 | 105 | 172 | 84 |
| Generate only | 210 | 104 | 170 | 84 |
| Approve only | 211 | 105 | 172 | 84 |
| Equal weighting of history in generation | 211 | 105 | 172 | 84 |
| Return disabled | 212 | 105 | 170 | 84 |
| Supervised ranking fixed before challenge | 211 | 105 | 166 | 82 |
| Best direct ranking | 213 | 106 | 168 | 82 |
| Drop previous errors | 212 | 106 | 168 | 82 |
| Rotate previous results within each stream | 213 | 106 | 175 | 86 |

Direct methods use both positions for application. The best of seven
by outcome was the joint ranker except for Calendar terminal, where it
was equal weights. The full procedure beat a circular reassignment across
streams by 5.43 paid hits on average in Blocks, yet lost three to rotating
outcomes within each stream. Replacing an entire history can change its
size as well as the match of observations to outcomes.

### Did generating and approving better proposals both contribute?

The full training trajectories generated 54 and 104 distinct proposals in
Calendar and Blocks. Only two and eight distinct proposals, respectively,
entered the stack. On the G4 terminal decisions, keeping the original
incoming state and switching off learned generation changed three lists in
Calendar and one in Blocks. It increased Calendar yield by one and left
Blocks unchanged. Switching off approval learning instead changed three
and two lists. It reduced Calendar yield by one and left Blocks unchanged.
Zeroing only the latest cue changed no terminal list in Calendar and two
in Blocks, losing two hits in Blocks. These local comparisons leave future
states unchanged. They differ from running each procedure on its own path.

### Did the learner observe the errors it needed?

| Task | Action | Decisions | Probes | Errors | Successes | Ties |
|---|---|---:|---:|---:|---:|---:|
| Calendar | Hold | 199 | 27 | 1 | 5 | 21 |
| Calendar | Accept | 9 | 3 | 1 | 0 | 2 |
| Calendar | Return | 2 | 2 | 0 | 0 | 2 |
| Blocks | Hold | 173 | 23 | 4 | 7 | 12 |
| Blocks | Accept | 13 | 4 | 1 | 0 | 3 |
| Blocks | Return | 6 | 6 | 3 | 0 | 3 |

Only the comparisons actually made provide feedback. Even if the evaluator
reveals every alternative on the realized training menus, accepting a
proposal could outperform holding in only one Calendar stream and two
Blocks streams. The screen required at least four. Extra observation
alone could not resolve the shortage on these fixed menus. Changing how
the learner acts could produce other menus.

## Continued learning and the source of the apparent gain

A separate evaluation continued each procedure from its own training
state. It could collect new history throughout window five. Application
counts below score the list that the same path would have read at each
step without substituting a comparison. They retain the comparisons'
effects on later decisions.

| Task | Procedure | Comparisons | Paid | Application on the realized path | Paid minus application |
|---|---|---:|---:|---:|---:|
| Calendar | Full | 26 | 206 | 210 | -4 |
| Calendar | Cold | 38 | 204 | 212 | -8 |
| Blocks | Full | 10 | 171 | 168 | +3 |
| Blocks | Cold | 22 | 164 | 168 | -4 |

Only the continued-use requirement for Blocks passed. Both tasks failed
the requirements for coverage, equal-start improvement and sustained
benefit. The design does not advance to an external experiment.

## How much did each stored decision matter?

The [post hoc audit](DIAGNOSTIC.md) evaluated 216 and 476 subsets of the
realized stream histories. We attributed each terminal gain by averaging
the incremental gain from including a record over all possible orders
of inclusion. In Blocks stream 1, an erroneous acceptance contributed
+1.5 hits and a correct refusal contributed -0.5. The stream's terminal
counts rose from 10 to 11 at G1 and remained at 11 through G4. Both
observed outcomes were -1 in the direction of switching versus holding.
Rotating them could not change the history. Removing errors reduced the
task's terminal count from 84 to 82 entirely in this stream. Any removal
of the same size within the acceptance category had to drop the same
record. In Calendar stream 3, one erroneous refusal contributed -1 hit.

The 32 action-matched deletion assignments yielded one distinct joint
history in Calendar and 26 in Blocks. Across all distinct permutations
of signed outcomes within streams, 6,534 of 10,800 joint assignments in
Calendar and 8,617,200 of 9,525,600 in Blocks achieved at least the
original terminal count. These are sensitivities to changing the stored
memory, not randomization probabilities for adaptive data collection.
Some permutations change the plausibility of earlier observations while
leaving later inputs fixed.

## Reproduction

Use the relative paths in [bundle.txt](bundle.txt) with Python 3.12
or later and the standard library. From this directory run

```text
python -B -E -S -W error -m unittest discover
python -B -E -S -W error evaluate.py
python -B -E -S -W error memory_audit.py
python -B -E -S -W error check_audit.py
```

The [main replay](evaluate.py) checks every trajectory and the
[summary](summary.json) byte for byte against the [lock](screen.lock).
Its last line is
`585164e6b634b7e504f604b0fc973d495dd93c08d6947c512192bd2d25827c75`.
The [independent evaluator](oracle.py) reconstructs drafts, votes,
paid positions and version stacks. A [separate calculation](check_screen.py)
verifies advancement decisions. The [memory analysis](memory_audit.py)
checks [all subset and permutation scores](audit.json) and ends with
`f92442173b4b8a7eed371cf30342779ff47e403f63a65b7be722fa911e31dd72`.
An [independent check](check_audit.py) sums insertion orders directly.
An initial synthetic test of a missing stream raised an index error.
The scorer now checks stream count before aggregation. The corrected
test passed before the data run. No training or evaluation path was
replaced.
