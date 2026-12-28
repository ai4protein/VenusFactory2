# Can a paid comparison improve the next ranking decision?

Development protocol. Freeze this file and the decision implementation
before scoring. Neither task is new. Neither is evidence of independent
confirmation. No publication or production decision is delegated to this
procedure. The [preceding program study](../program-trials/README.md)
found that requiring exploration on four of six reads put even the best
observed programs below direct ranking. A post hoc check on its 52 audits
found 202 hits from joint ranking and 186 from choosing the best pilot
column or equal weights. Here exploration is optional. This design learns
which edit to propose and how to judge a switch. The outer learning rules
are fixed. No model is needed for the development screen.

## Public inputs and timing

Use the rank columns and judgments exactly as released. No new labels.
A pool contains eight articles. Each of the six columns is a permutation
of 0 through 7, with 7 best. In order the columns concern title words,
abstract words, title trigrams, abstract pairs, document form and joint
linear score. Index from zero. All ties prefer earlier rows unless stated.

* Calendar uses [DrugProt](../reading-edits/README.md) panel.json with
  SHA-256 66d4f474a35ab453030767acdc22dc1d88015f7dcdda5bd662be63318c32a388.
  The outcome is index membership. Use all eight journal streams. Train
  separately over the first four publication windows in stored order.
  Reserve window five within this development screen for comparison of
  frozen learners. These are retrospective windows, not decision dates.
* Blocks uses the [BioCreative VI](../selective-review/README.md)
  transfer.json with SHA-256
  620294e5faa8fcd0e5a3f955ec514c08a7a0e3e8dbd7cfa0ba8ae3fa1eee1ffb.
  Use support only. The outcome is an article relevance judgment. Flatten
  the 32 groups in stored order. Make eight consecutive streams of 40
  pools. The first four windows have six pools each. The remaining 16
  are the comparison window. This is an artificial ordering. Do not read
  chronological or topic structure into a stream.

The two tasks have different labels. Do not pool them for inference.
The same feature fits and the use of publication volumes to construct
calendar streams limit generalization. Past analyses of these numerical
panels preclude an unseen-data claim.

## Version, observation and budget

Use integer arithmetic. A version consists of six nonnegative integers
summing to 120. The starting version J puts all mass on column 5.
Keep a stack of installed versions. Pin the first choice to the top
row of column 5. For the other position a version picks the remaining
row with greatest dot product. Only the second position is contestable.

Before seeing either label the learner must choose a version and exactly
two articles. In application it reads the anchor and the selected runner.
In a probe it gives up the anchor and reads the selected runner and a
distinct rival. The sign of the runner difference is the exact effect of
the recorded decision versus this rival because the anchor cancels.
For a refusal the rival is the highest scoring different alternative.
For a switch the rival is holding. This need not reveal the best action.
Only probes can provide a signed decision outcome. In both cases the cue
for the next decision is the six ranks of the first read minus those of
the second, multiplied by first label minus second label. Initial cue
is six zeros. A tied pair produces zero.

## Candidate generation

Define prior b=(2,6,2,3,1,6) and base utility u(row)=b dot ranks.
For cue x and each past probe with input cue z and observed cue y,
give it weight 1 plus a second unit if x dot z is strictly positive.
When using the unconditioned control the weight is always 1. For each
column j form

    score_j = max(1, (b_j + x_j) (2 + sum weights) + 3 sum weight y_j).

Discard all historical terms for the cold generator. For the constant
proposal control set x to zero as well. Normalize scores to mass 120
by flooring exact quotas and assigning remaining units to largest
remainders, lower indices first. The draft uses this vector directly.
There is no expression splice, recursion or overflow fallback.

## Approval and reading

Available actions are hold H, accept A and return R. H retains the
stack, A pushes the draft and R pops the stack to expose its predecessor.
R requires a predecessor. Exclude all offers with the same runner as H.
If A and R have the same runner allow R only. Score H as zero. For each
eligible move let d be u(new runner) minus u(held runner). Its context
is (move, sign(d), number of columns preferring new over held). Each
past probe of that move records its result in the orientation move
minus hold even if H won the vote. A record weighs 1, plus 1 if signs
match and 1 if counts match. Let n be the sum of weights, and s the
weighted sum of probe results in {-1,0,1}. The learned vote is

    d + 40 s / (3+n).

With cold approval use d alone. Resolve ties H before R before A.
The comparison is the selected move against H, or on a refusal the
best eligible move against H. If no move is eligible do not probe.
Otherwise probe when the absolute vote of this comparison is at most
12. The fixed threshold compares expected advantage to the cost of
uncertainty only heuristically. It is not a statistical confidence bound.
Always log the chosen list, the two paid reads, new version, context,
previous cue and the observed signed feedback if any. A probe with
positive move outcome following H is a false refusal. A negative move
outcome following A or R is a false acceptance or false return.
Ties are never errors. A nonprobe cannot enter the probe history.
The full audit may reconstruct every counterfactual after the decisions.

## Learning and testing

At each training pool use the full procedure, including the option to
skip exploration. Update after the paid pair, never using the other six
labels. Carry the stack, cue and probe history over windows of a stream.
Freeze the history at G0 (empty) through G4. Store every attempted move.
For a separate end-to-end comparison also train cold, generate-only,
approve-only, unconditional, no-return, never-probe and always-probe
variants from scratch. Cold removes both learned components. Unconditional
changes only the generator's weights. G0 still reacts to the current cue.

Use two complementary evaluations on window five.

1. On-policy continuation. Start each arm with its own training state.
   Continue live, including learning and exploration on every pool.
   Report paid hits separately from counterfactual application hits.
2. Equal-start challenge. For each checkpoint of the full arm reset the
   stack to J and cue to zero. Freeze the learned generator and approval
   memory for the whole challenge. Within each consecutive pair of pools,
   decide on the first with optional probing and on the second with
   application only. Carry the installed version and paid cue from each
   pool to the next, resetting neither between pairs. On an odd final
   pool apply without probing, count it in the total and separately from
   the second pools. Every arm pays exactly two reads per pool. Include
   pools without meaningful alternatives. The second pools measure how
   well the frozen procedure uses a new observation. No fifth-window
   outcome can enter the parameters of a checkpoint.

Use the same stored histories to separate generator and approval effects
in the equal-start challenge at every generation. Evaluate full, cold,
generation alone, approval alone, unconditional generator with learned
approval, constant proposal with cold approval and full without return.
For a matched approval test also replay each full decision with identical
incoming stack, cue and draft but cold approval. For a matched generation
test substitute only a cold draft, retaining the gate. Record actions,
executed versions, application lists and terminal outcomes. These local
effects do not include downstream changes of stack.

At G4 compare all seven nonidentity circular shifts of histories among
streams in the same task. Also use a within-history reassignment:
rotate the signed move results forward by one probe with wraparound,
holding the move, original input cue, context and move-minus-held rank
differences fixed. Reconstruct y from the reassigned result. This is a
counterfactual intervention on the learner's memory, not a simulation of
a new realized trajectory. Include a memory dropping all observed errors
and one dropping all informative correct decisions, retaining ties.
For a supervised reference normalize

    max(1, b_j (2 + probe count) + 3 sum y_j)

as above and keep that fixed version throughout challenge, with direct
reading. Also compare against all six unanchored individual columns and
unanchored equal weights used directly. Report the best of these seven
for each outcome as a retrospective comparator. All challenge arms use
the same number of application and support positions. Fixed comparators
can spend every position on application. Account for shared training once.
Do not treat additional computations as new articles.

## Advancement conditions

Assess the following separately on both tasks. All are required before
a new writer campaign or a new evaluation panel for this design.

* For each decision type H, A and R the full training run must actually
  encounter a strict error in at least four streams with a later training
  decision and also a strict success in at least four streams. At G4 the
  two matched interventions must each change at least four terminal
  lists, across at least three streams.
* On the equal-start challenge G4 must beat G0, unconditional, generation
  alone, approval alone, no return, result rotation, average shifted
  memory, memory without errors, supervised and best direct on paid and
  terminal hits. For both outcomes require at least 0.02 more hits per
  pair than G0 and best direct. Each matched intervention removing one
  learned component must reduce terminal hits in aggregate.
* The mean G3 and G4 advantage over G0 must exceed the mean G1 and G2
  advantage on both outcomes. Dropping any one stream must leave the
  G4 versus G0 difference positive for both. On-policy full continuation
  must beat cold and the best fixed direct method on paid hits.

Use exact totals or rational arithmetic for decisions. Report differences
per pair with descriptive paired percentile intervals from 20,000
bootstrap draws of eight whole streams per task, resampling streams with
replacement from Python Random(77139) restarted for each task. Divide
the summed difference by total pools in the draw. Use zero-based positions
500 and 19499. For fixed methods use the full-task winner, ties by column
order. Shifts couple streams. These intervals condition on the realized
assignments, historical development material and learned checkpoints.
No individual pool, repeated control, challenge or checkpoint increases
the eight-stream count. Save the full trajectory and all failures. Verify
decisions and learning independently before interpreting results.

## Implementation decisions fixed before the run

* Before collapsing identical runners, remove R in the no-return arm.
  Always-probe requires both permission and a rival. In a duel read the
  selected runner first. In application read the anchor first. The cue
  is invariant to reversing both observed rows and their labels.
* Store move minus hold for each probe. A strict success means H with
  negative outcome or A/R with positive outcome. Nonprobes have no known
  outcome. Shift within-history outcomes by assigning the last one to
  the first probe. Between streams, shift k means using history i+k
  modulo eight. Only the full training history is manipulated for
  equal-start comparisons. Removal of errors can change sample size.
* To separate the current cue from the carried stack, include a matched
  decision with the same incoming stack and memory but zero input cue.
  For a size control at G4, delete the same number of records as deleting
  errors, separately within each realized action H, A and R. Use 32
  equally weighted deterministic assignments. For assignment r from 0
  to 31, order the zero-based indices within each action by the SHA-256
  of ASCII "duel/task/stream/r/index" with task calendar or blocks and
  decimal stream, r and original zero-based record index within memory.
  Delete the required count from the front. Preserve the chronological
  order of the survivors. This is descriptive, not a randomization test.
* Log offered runners even when excluded. Compare probes to executed
  decisions, not a retrospective best. Report actual paid yield and
  full-label counterfactual application yield separately. Normalization
  of direct rank vectors uses the same integer convention as the draft.
  A direct top two ranks by score across all eight, without pinning.
  Shifting entire streams may change sample size. The odd tail of a
  challenge has no contribution to terminal or matched terminal scores.
  All mentions of pooled choices mean summing hits then dividing by
  eligible pools, not averaging window or stream means.
