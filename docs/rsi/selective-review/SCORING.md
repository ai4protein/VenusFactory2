# Scoring details fixed before transfer

These definitions implement the [protocol](PROTOCOL.md). We recorded them
during development, before transfer data collection. The eight replicate
indices share a first-stage and second-stage draw seed across all comparators
within each episode. They describe randomization variation conditional
on one set of documents. They do not enlarge the episode count.

## Common histories

For episode i and replicate k form the two-stage seeds specified in the
protocol. Start separate, identical sessions for all arms. Replaying one
log with a different updater always uses the inclusion probabilities in
the log, including the probabilities for checks that depended on the
originator's proposal. A cross-history contrast measures the information
in the acquired records as a whole. It cannot isolate ticket selection
from the effect of changing the proposal that guided selection.

For the label-order intervention use one independent sequence of six
fair coins per episode and replicate. Use Python Random(970000 + 100*i + k),
one randrange(2) per pool, reversing that pair of labels on a one.
Preserve selected positions, tickets, probabilities, first-stage state
and all other records. Recompute the proposal and gate from this log.
Which check records were collected can retain indirect information about
initially observed labels. This is a sensitivity measure.

Let S(i) denote the number of hits on the 20 acquired positions across
both stages using history origin i in stage two and T(i,j) the number on
eight terminal positions with updater j. Report S/10 and T/4. Both
are hits per two reads. Combined yield is (S+T)/14. Require an increase
in the actual path's combined yield and report the contrast for changing
history alone as well. Comparing the full two-stage programs instead of
the common start uses actual ancestry in both stages. Fixed scorers consume
no training reads and get no synthetic compensation.

## Approval and errors

Let H, A, R denote holding, adopting and reverting. Use two sets of
comparisons. For timing hold the inherited ranker, observations and G0
offer fixed and replace only the gate expression. Additionally report
outcomes for the actual generated proposals. Require evidence under both
comparisons to attribute improvement to better switching. Forced actions
fall back to H when unavailable. Disabling reversion excludes R from the
final competition and leaves adoption scores unchanged. Require G4 to
beat G0 on the same menu for the gate-only comparison. Identical offers
cannot be promoted under a new name.

For each final decision sum test hits over all four pools before dividing
by four. Let H, A and R also denote these three utilities and M the
maximum among available actions. Use the following unconditional costs
and retain zeros. Strict comparisons use integer hit totals.

* Wrong adoption costs max(H-A, 0) if adopted.
* Wrong rejection costs M-H if held.
* Wrong reversion costs max(H-R, 0) if reverted.
* Regret is M minus chosen utility. Choosing a better switch while missing
  a still better one can incur regret even when the other costs are zero.

Report how often actions are available, selected, strictly beneficial,
tied or harmful against holding. For holding count a tie with the best or
a strict miss. Report the number of distinct episodes involved. A drop
in cost due solely to not using an action does not establish timing.
In each menu G4 must take each action and use at least one strictly
beneficial reversion. Evaluation uses the complete test panel but none
of these labels enters a selection, program, prompt or continuation.

## Operational claims

The analysis averages lines and replicates inside each episode. Compare
control procedures with their actual programs at G4, using the same
linked G0 histories where specified. Estimate every difference from
unrounded episode totals before bootstrapping. A positive advantage
in label order is required at each updated generation, along with
positive successive changes from G0 onward. Invalid programs stay in
the analysis with their inherited behavior. The delivery requirement
for a joint claim is separate. Scope is limited to one model endpoint,
one developer corpus and one external source.

## Additional diagnostic before any external outcomes

The first stage has no predecessor. The second stage cannot have
experienced an earlier rollback. Its delayed rollback field must therefore
be zero. No claim about using past rollback errors can follow from the
two-stage primary test.

Use the same ten support pools in three stages of three, three and four
pools with respectively one, one and two proposal pools. Each linked
program runs all stages from the original start. Use seeds
1300000 + 100*episode + 3*replicate + stage with zero-based indices.
Repeat only the third stage from the same state without the last decision
record, hence suppressing the corresponding delayed error input. Compare
actual and suppressed decisions, terminal yields and use of the signal.
Separately evaluate the displaced choice on the complete two proposal
pools after decisions are frozen. Include both the delayed estimate and
the complete retrospective comparison, since a positive estimate can
be wrong. Neither the unused outcomes nor the effects of suppressing
feedback can modify any program. These data share articles with the
primary comparison and cannot establish independent replication.

Proportional ticket vectors give the same probabilities but integer
random number generation can select different pairs at different total
masses. Audit how often the live and initial samplers differ in their
distributions and how often draws differ despite identical distributions
on the same second-stage pools. A change of draw alone is not evidence
of a better sampling policy.

### Diagnostic decomposition of transitions

To localize a loss or gain, run all eight combinations of adjacent linked
programs on the same inherited state and pools. Index combinations by a
bit mask. Bits 1, 2 and 4 replace the old sampler, editor and gate,
respectively, with their new counterparts. Reacquire observations using
the same random seeds, even if the model would have selected different
articles. Divide the change in terminal hits among the three components
by averaging the marginal effect of replacing each over all six orders
(Shapley values). Record the entire eight-cell table per replicate and
line. The three contributions must sum to the observed change before
any averaging. Report paired uncertainty for each contribution. This
describes differences between two realized programs. It cannot identify
why a writer proposed a change.

For each menu also report the hindsight gain available above holding.
Separate the change in this opportunity from the change in regret.
A weaker proposal can reduce regret by leaving fewer good options.
In the three-stage diagnostic separate the response to a preceding
action that proved harmful on both subsequent proposal pools taken
together from the response to all other preceding actions. Count changes
of action and contributions to the net gain unconditionally, including
zeros for paths outside each group. All of these analyses are secondary.
The criteria for the four primary claims stand independently.

### How informative is a delayed alarm?

For the fixed third-stage proposal lists compute the sharp minimum and
maximum of the two-pool signed difference in hits using only the four
observed labels. Its minimum is the observed difference minus the number
of unobserved positions unique to the retained lists. Its maximum adds
the number unique to the counterfactual lists instead. Either endpoint
can be attained by setting the corresponding unseen binary labels.
A strictly positive minimum certifies harm. A nonpositive maximum rules
it out. The remaining paths are unresolved without assumptions.

After the paired third-stage decisions close, use all labels in these
two pools to integrate the estimator over all 28 x 28 possible independent
draws from those fixed proposal distributions. Its signed expectation
must equal the full difference divided by two. The mean of its positive
part can exceed the positive part of that expectation. Report the excess,
the probability of a positive estimate and the respective contributions
of false signals and missed harmful actions. Store these four quantities
in millionths, rounded after exact enumeration per path. This calculation
conditions on the programs, earlier draws and choice of pools. It does
not establish accuracy for future literature. No full label vector or
derived diagnostic is supplied to the writer or to a ranker.
