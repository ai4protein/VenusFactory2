# Do past mistakes change the next program decision?

This is a development screen for a new study, using only previous public
numerical records. It cannot establish independent transfer. In the
[previous comparison](../selective-review/README.md), no development
wave followed a rollback. The panel supplied no evidence about learning
after such a mistake. Program replacement in that study was automatic
for valid submissions. Here we evaluate installation, refusal and return
of **whole programs** with a later outcome for each decision. Prior work
already studied [self-assessment](../live-revision/LOOP.md) and
[retention](../stability-review/README.md) in other tasks.

## Locked inputs and units

Use the three aligned writer lines of four valid local Codex submissions
in the [program record](../selective-review/programs.json) as successive
donors. Use the earlier G0 as the root. Never use any invalid submission
as a replacement. The only article source is the support partition of the
previously published [transfer panel](../selective-review/transfer.json).
These are BioCreative VI training documents. The model submissions predate
acquisition in that study. Investigators have seen the previous results.
No new model calls, external data or held test outcomes enter this screen.

Flatten the 32 support blocks in stored order. Each contains ten pools
of eight. Form 13 consecutive development blocks of 24 pools. Leave the
last eight pools unused. Each block contains four chronological steps
of the **simulation**. This order does not indicate publication dates.
Each step uses three disjoint pilot pools followed by three disjoint
audit pools. No cross-block learning except in the explicitly mismatched
control. Use each block with each of the three lines. Lines, programs,
actions and histories do not enlarge the block count.

## Evaluating a whole program

Each program runs from the same initial joint linear ranking with no
predecessor for one triplet. The program requests two labels from the
first pool to propose an edit, two from the second to assess it, then
uses the retained ranking for two test positions in the third. Evaluate
the exact expectation over all 28 x 28 pairs of draws, including the
dependence of the second draw on the proposal. Use the same engine
and [sampling law](../selective-review/PROTOCOL.md) as in the previous
study. Pay six program reads for every path. The offline evaluator
requires all 24 binary labels per triplet for exact counterfactual
integration. They are shared across programs. No program receives
unrequested labels. It receives no target label.

Let S be expected hits on the first two pairs, T expected hits on the
third and V = S + T. Use V to choose among programs. Report V/3 and T
separately in hits per two reads. A method should earn the cost of its
exploration. Compare against directly using the original joint linear
ranking for all three pools and report all other single columns and
equal weights. A gain in reading during selection cannot substitute for
a gain in terminal performance.

## Program history

Use a stack of actual installed programs. A step starts with the
incumbent H, a candidate A derived from the new donor and, if available,
the immediately displaced program R. Exclude A if identical to any
program on the stack. Rank by pilot V plus the prior correction
specified below. Ties favor H then A then R. On acceptance push the new
program, on refusal leave the stack intact and on return pop the top.
Commit the action before accessing the second triplet. Audit all options
on this new triplet and send evidence to the next step only. A return
restores a complete sampling, edit and within-program decision procedure.
Weights learned inside one triplet do not persist to the next. The
outer learning algorithm is fixed in this screen.

For an acceptance or a rollback, compare the executed program with
holding. For a refusal, compare with the best available alternative,
preferring A over R on a tie. A mistake requires strictly lower V.
Keep signed effects, ties and all unchosen outcomes. The gap d is the
positive audit difference between that witness and the executed program
on mistakes, zero otherwise. Also record regret relative to the best
available option, including when a beneficial switch misses a better one.

Only the most recent closed decision is used. No intervention is made
when d is zero. When d is positive, let L be the executed program and
W the witness. Two independently switchable responses are tested.

* For generation, if the terminal advantage of W exceeds its advantage
  on the first two pairs, repair the donor's edit and inner gate. Otherwise
  repair the sampler. For each selected expression that differs between
  L and W and between the donor and W, mix the donor expression with
  that of W with weight d/(1+d) on W, rounded to millionths using
  ties to even. Ignore zero weight. Use bounded arithmetic with the
  original node and depth limits. If the mixed expression exceeds a
  limit, graft the corresponding W expression and count the fallback.
* For approval, let J be the set of the three expression positions at
  which W and L differ. For an eligible program P add to pilot V

      d / (2 |J|) times sum over j in J of (I[P_j = W_j] - I[P_j = L_j]).

  This favors the repair relative to the last mistake by d for a complete
  match. It does not transfer any advantage for an unmatched component.
  Equality is structural. These scores are predictions to test, with no
  guarantee of identifying causal effects of individual expressions.

A fresh donor can fill the next slot after a refusal, an adoption or a
return. A failed audit cannot be treated as evidence of zero harm.

## Comparisons and stopping rule

Run two analyses separately. Each comparison allows the same menu slots,
triplet budget, source labels and assessment schedule. A duplicate
candidate or a missing predecessor cannot be deployed or exchanged for
another attempt.

1. **Matched action experiment.** Before step 2 and, separately, step 3,
   install all earlier donors in order by assigned acceptance. At the
   index step offer the unmodified donor and assign each available action
   in its own fork. Report assignment, not the frequency of natural
   behavior. Within each fork evaluate the next step from the resulting
   state in the following conditions. Use the original donor and pilot
   gate (neither), repair only, approval correction only, both, and both
   with the indexed feedback of the next block cyclically, within line,
   step and assigned action. The latter control keeps the same versions
   and moves the measured outcomes including zero gaps. Do not rotate
   audit outcomes of the step being evaluated. Report the effect of
   correcting the gate at a common proposal, of changing generation at a
   common gate, and their interaction. Include all paths in each mean.
   Analyze the subsets with actual earlier mistakes as diagnostics.
2. **Autonomous histories.** Start from G0 at step 1, with no forced
   adoption or return. Run neither, repair only, approval correction only
   and both, each using its own completed history. Also run both without
   permitting a return, always hold, always adopt if eligible, and always
   return when possible (hold otherwise). Compare current and future
   opportunities under each strategy. Keep the same four donors regardless
   of earlier decisions. Compare G0 started afresh at each step as the
   always-hold arm. For all live comparisons report each step separately.

The following are feasibility thresholds set before the new runs, not
hypothesis tests. Count distinct blocks, never lines, in the coverage
conditions. Require all of these before advancing this mechanism to a
new model campaign or acquiring confirmatory data.

* Each assigned action must incur a mistake in at least eight blocks,
  and returns must also benefit over holding in at least eight. For
  each action, a mistake must change a subsequent decision (both versus
  neither) in at least four blocks. Count decision changes by action
  and count changes in the executed code separately.
* For every assigned action, require strictly positive subsequent mean
  V and T differences for both versus neither and versus rotated
  feedback. Use all blocks including those without errors. Require
  the later pooled V advantage over neither to exceed the earlier one.
* In autonomous use require all three types of error before the final
  step in at least four blocks each. Require at least one beneficial
  return. Over steps 2 to 4 require both to beat neither, always hold,
  the no-return arm and direct use of the joint ranking in both V and T.
  Require separate positive V contributions from generation only and
  correction only compared with neither.
* Require exact independent reconstruction of all program values,
  decision paths and budgets. Retain all failures. A positive screen
  would justify further tests, not a claim of learning or transfer.

Report per-block estimates, line means, and marginal 95% intervals
using 20,000 draws of 13 blocks with replacement from Python Random(471041).
Use zero-based positions 500 and 19499. For comparisons involving
circular reassignment also report the mean against all 12 nonidentity
circular rotations as a sensitivity analysis. Neighboring blocks are
coupled for rotated comparisons. Treat those intervals as descriptive
summaries of the fixed pairs, not uncertainty under fresh reassignment.
Use exact rational arithmetic in all decisions. Do not count a displayed
zero due to rounding as a tie. All bootstrapped block means are
rounded to the nearest trillionth before resampling only. Decisions and
feasibility conditions use the exact values. For the additional mean
effect following harm, divide the unconditional both-minus-neither mean
by the observed fraction harmed. This is an identity because the rules
coincide whenever the observed gap is zero.

## Reassignment and audit details

For each line and block, the first three forced installations form the
common sequence. Indexing an action replaces only that step's assignment
and starts the immediate next comparison from the corresponding stack.
The two indexed comparisons overlap in time. They are not two independent
samples. Reassignment holds the version identities and assigned action
fixed, using the other block's already closed outcomes of that same
step. It never uses the next audit. All rotational controls are confined
to the one-step forks. In the no-return arm keep the full menu for
feedback and regret, excluding return only at selection. The controls
that force one action use the unmodified donor and the raw pilot scores.

The unit for each coverage threshold is a block across steps and lines.
A change must follow a mistake in the same assigned trajectory to count.
For autonomous exposure and benefit thresholds use the arm with both
responses enabled. Count beneficial returns at any step. Use the six
positions of the audit triplet for V and its last two for T. Split
the decision sample from the outcome sample even in the fixed arms.
Keep one record for every step, including uninformative ties. Identifiers
are hashes of normalized JSON, with generations indexed separately.

The old within-program delay inputs are zero when starting each triplet.
The new feedback is from a completed program comparison one level above
those expressions. Each comparison has at most three available programs.
Evaluate them on identical documents. Repeated evaluation of a given
program and triplet may use a cached exact value. Log the number of
distinct computations separately from the number of nominal reading
positions. Reusing previously graded documents for this development
screen consumes no new human annotation or model budget.
