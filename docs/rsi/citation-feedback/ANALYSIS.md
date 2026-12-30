# Planned evaluation of learning and succession

## What would count as improvement?

An author can write a better fixed rule without improving its ability to
learn. A better draft can also fail to take control. Test these claims
separately on all [later target journals](ALLOCATION.md). The index g is
the submission round, from 0 (the common root) to 4. Do not select a
best generation or a best author. Include every reserved writer block,
including carries, ties and uninformative decisions.

Let Y be mean reciprocal rank (MRR) after four aligned adaptation batches,
C the same draft with empty memory and R the same draft after four
reassigned batches. Evaluate them on identical target-journal decisions
with the primary retrieval triples. Define L = Y - C and H = Y - R.
L measures whether access to history helps the draft. H measures whether
the link to the right history helps beyond the marginal performance of
the methods. These deployment controls are distinct from the three
[writer histories](AUTHORING.md). Cross all three histories with all three
adaptation conditions. The attribution of improvement to feedback requires
more than an increase in L if C deteriorates.

Let S be the MRR of the draft approval function on common comparisons of
eight selectors after aligned adaptation, with held triples as specified
in [the decision protocol](GOVERNANCE.md). Let P be the MRR of the active
version on a journal's own succession path, also after aligned adaptation.
P prices exactly the versions actually installed, retained or restored in
this offline replay. Scores for unselected alternatives come from the
same held queries. For P the later path is evaluated after the actual
decision, without feedback from any terminal query.

Only the earlier period may be used for authoring. Commit the frozen
writer archive and decision code before releasing late observations.
Use the same fitted title model everywhere. At observation release,
compute choices from late support answers and A1, A2 and B1 only
for evaluation journals. Before opening B2 commit all paths, comparisons
and ablations, with a separate digest for each action file. Repeat the
decision calculation with altered or unavailable terminal inputs and
require identical actions. Check all remaining acquisition commitments
when opening B2. Recompute all numerators independently of the primary
aggregation code before interpreting effects.

## Contrasts fixed before the first request

Use held B2 retrieval utility throughout. Each journal contributes equally.
At retrieval level average four queries within each of 24 decisions.
For common approval, average a further 24 decisions from the approved
selectors. Totals are rounded only at the query level and expressed on
a common denominator of 2,304,000,000. All sums, differences and signs
in [the contrasts](contrasts.py) use integers. Positive favours the
specified improvement. The following 53 comparisons share one family.
Here M denotes matched writing, and the two writing controls are reassigned
and absent. Changes compare G4 with G1 so that authoring once cannot by
itself count as continued learning. Root contrasts include that first draft.

* **Learning, 19.** L4 and H4 in M. G1 to G4 changes in Y, L and H in M.
  G0 to G4 changes in Y and L in M. For Y and L, differences in change
  from G1 and differences in final level between M and each control.
  Finally compare Y4 in M with each of method mean, ridge, raw audit
  and joint origin plus audit. These four controls see the same legal
  options and outcomes on adaptation journals.
* **Judgment, 18.** For S and P in M, changes from G0 and from G1.
  For each quantity, differences in change from G1 and in final level
  against each writing control. Compare P4 in M with the following six
  paths on the same submissions. Install every new legal version, use
  raw audit, subtract one standard error, use raw audit with no return,
  reuse the first anchor, or suppress restoration in the active rule.
  In the last path compute native scores with all legal alternatives
  visible but prohibit choosing a predecessor. Each comparator maintains
  its own stack. A path with the next journal's evidence is diagnostic
  only because it couples observations across journals.
* **Persistence, 16.** For each of Y, L, S and P in M, test the four
  adjacent improvements including G0 to G1. Show all increments, notably
  G2 to G3, even if an end-to-end gain is positive.

## Precision and decision

The unit of replication for transfer is the journal component. An author
block groups the three writer histories. The same block participates in
each journal. Use 50,000 draws with the fixed standard-library generator
and seed in [the analysis code](contrasts.py). For each draw resample
eight blocks and then n journals independently with replacement. Retain
three versions of the draw, varying only journals, only blocks, and both
by the product of their counts. Keep draws paired across all methods,
arms, versions and contrasts. The crossed resampling follows the
row-and-column principle of [Owen](https://arxiv.org/abs/0712.1111).
Report 2.5 and 97.5 percentile endpoints and a one-sided lower percentile
at 0.05/53, linearly interpolating between ordered sums. These are
approximate resampling bounds. Eight author blocks provide limited
information on their tails. Shared calibration data, a single model
service and dependence between journals limit generalization. The
bounds are conditional on the sample construction and the development
and adaptation sets. They are not exact randomization intervals.

For a directional finding require positive adjusted lower bounds on all
three analyses, at least six positive block means and positive aggregate
means after deleting any one journal or any one author block. A full
claim of sustained joint improvement requires all three groups to pass.
In addition require point estimates of at least 0.005 MRR for L4, the
G1 to G4 change in L and the G0 to G4 changes in Y, S and P. This
resolution is the same as in [the development check](CAPACITY.md).
Report estimable individual effects and their limits even when the
joint test fails. Do not interpret failure to establish improvement as
proof of equivalence. Passing these criteria alone would not demonstrate
unrestricted self-improvement, real-world research quality or biological
discovery.

## Prespecified diagnostics

1. Price regret against the best available action, changes versus
   keeping, ties, error contributions and opportunities by type. A keep
   with a superior installation available and a keep with a superior
   predecessor available are distinct. Report both and their overlap.
   Show all errors and a breakdown at the 0.005 threshold. Give counts
   of distinct journals, blocks, legal comparisons and acting versions.
   Do not present the number of slots as independent evidence.
2. For every valid proposal compare the declared aim to the incoming
   draft on the same journals. Compare again to the proposal with its
   declared component reset to the incoming expression. Unchanged
   expressions have zero isolated effect. Flag a declaration supported
   in direction only if both comparisons favour it. For decline, install
   and restore use negative summed retrieval regret incurred by that
   action divided by all 24 choices, including when the action is never
   taken. Also report action frequencies. These are controlled changes to
   submitted expressions, not general causal effects or new discoveries.
3. Compare the root and each checkpoint under A1 reuse, the other
   journal's A2, and B1 instead of A2, changing only the decision audit.
   Use no B1-based retrieval choice in a subsequent B1 approval. Test
   reversed retrieval on the four paragraphs, and transfer to disjoint
   triples of retrieval methods, as separate sensitivity checks.
   On the original choices report top-one and top-five recovery and
   pairwise discrimination. Report every fixed method alone. The best
   single method selected in hindsight is descriptive.
4. For each G4 draft replay adaptation while skipping updates on
   each type of costly mistake in turn. Within each batch make all
   choices first. Omit only decisions of the specified type with regret
   at least 0.005 in that replay. Do not change their prevalence by
   selecting on terminal journals. Compare with omission of the same
   number of decisions from the unmodified adaptation path in a fixed
   hash order within batch. Report counts and allow the later mistakes
   to change. The state trajectories can diverge. This is a mechanism
   check, with no claim of equal information.
5. For G2 to G3, separate changes in submitted rules, active versions,
   approval on fixed offers and ability to use history. Cross the G2
   and G3 update components (partition, credit and weight) with the
   G2 and G3 choice expressions. Attribute their interaction symmetrically
   by averaging the two orders of replacement. Include failures and
   versions never installed. Inspect publisher deletion, journal-level
   signs and control dependence. Report missing publisher information.
6. Record all material failures, reported token counters and actual
   resource variation. Use the same checkpoint and cost accounting for
   successes and failures. Keep these analyses descriptive outside
   the fixed family. No extension can retroactively change its outcome.
