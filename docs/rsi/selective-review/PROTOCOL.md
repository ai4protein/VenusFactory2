# Which articles should a revision inspect?

This study of literature screening separates the choice of feedback from
the use of that feedback. In the [full-label pilot](../reading-edits/README.md)
an editor improved weak parents, degraded both leading parents and failed
the criteria for further experiments on that design. The present design
starts from a strong ranker, makes a randomized choice before each observation
and withholds six of eight labels throughout revision. The previous
full-label editor, its unused partitions and its success criteria remain
unchanged. Only its public training ranks serve as historical material.

## Stages and independent sources

1. Write and test the policy interface, sampling, delivery procedure and
   this protocol. Use the [public development panel](../reading-edits/panel.json)
   from [DrugProt](https://doi.org/10.5281/zenodo.4955411). The outcome is
   presence of an article in a curation index. Development results, including
   the earlier study of this panel, are known to the investigators.
2. Freeze all submitted policies, acquisition paths, status records and
   the new scoring code before acquiring any external outcomes in this
   study. Preserve every submission including invalid or failed deliveries.
3. Transfer once to the document triage task of
   [BioCreative VI](https://aclanthology.org/W17-2321/), using only two
   document members of the [official NCBI archive](https://github.com/ncbi-nlp/BC6PM).
   This second task has direct article relevance judgments. No interaction
   identity, classes or biomedical effects are extracted or evaluated.
   Historical DrugProt development excluded all NCBI triage identifiers
   and normalized titles. Earlier [sampling](../judgment-support/README.md)
   had access to this archive and checked test labels for integrity.
   [Prior work](../review-adaptation/README.md) used training documents.
   The new programs have no access to the transfer articles, test scores
   or tables. This is a cross-task test of the frozen procedures, with
   no guarantee of absence from prior work or model training.

Exclude records across both NCBI partitions with missing fields, repeated
article number, repeated normalized title or body, or missing judgment.
Count nonempty keys before filtering. Use the same normalization, text
features, fixed fit and six rank columns as the earlier
[projection](../reading-edits/projection.py). Sort each split by the SHA-256
of ASCII vf-transfer-2/ followed by the article number. Use the first 1,024
training documents for a common feature fit. Take 32 episodes, each with
ten consecutive support pools of eight from the remaining training articles
and four evaluation pools of eight from the test articles. No document is
reused within this partitioning. Exclude any remainder. Stop if either
split lacks capacity. Episodes are artificial blocks, not natural independent
biological topics. Inference conditions on this corpus, feature fit, article
grouping and realized language model programs.

## Selective observation

Each reading pool has eight rows with six ranks, 7 highest. A literature
ranker has six nonnegative integer weights summing to 120. Its shortlist
contains the two highest dot products with ties resolved by lower row
index. Every learning run starts with all weight on the joint linear ranker,
the second strongest fixed parent in development. It has no predecessor.

Each submitted program can rewrite three bounded arithmetic expressions.
The [session](../../../src/agent/scientist/evidence_lab/active_screening.py)
applies the sampling expression to each row and clips its truncated integer
ticket count to 1 through 16. Set Z to the sum of products of the two
ticket counts over all 28 unordered pairs. A pair i,j has probability

    (Z + 84 w_i w_j) / (112 Z).

One quarter of the distribution is uniform. The inclusion probability of
i is 1/16 + 3 w_i (sum(w)-w_i) / (4 Z). Store the exact distribution
before revealing the two selected bits. Every unselected label remains
unobserved by the policy. Seeds and within-pool order are independent
of labels. When the scoring program knows all labels it must still supply
only those requested and keep evaluation data outside the session.

On each proposal pool let b_i denote (label_i - 1/2) divided by the
inclusion probability, for selected rows only. Compute each ranker's mean
over pools of sum_i b_i (rank_ij/7 - 1/2) and of the estimated gain versus
the current shortlist. The contribution to the gain of switching from H
to A is sum_i b_i (I_Ai - I_Hi). Equal list lengths cancel the constant.
For fixed lists the expectation is the complete difference, even if the
selection probabilities depend on both rankings. Choosing a new proposal
or the winner from these estimates does not inherit unbiasedness.

The edit expression generates support per column. Round to millionths,
retain positive support and blend in equal proportion with incumbent
weights using largest remainders. Zero support leaves the incumbent
unchanged. Freeze that proposal before sampling separate check pools.
The gate expression scores adoption and, when possible, reversion on
the check readings. Hold scores zero. Ties favor hold then adoption.
Exclude adoption of an exact copy of the incumbent or predecessor.
Adoption pushes the incumbent onto the stack. Rejection keeps it and
reversion pops a real predecessor. The next proposal pools estimate the
cost of the preceding choice compared with holding, or of a hold compared
with the rejected offer. Positive parts of these noisy delayed estimates
can inform both the next edit and gate.

## Development and budgets

G0 is shared executable code. It samples disagreements preferentially,
edits using the centered rank association and decides using the estimated
check gain. For each of the first four chronological windows, run the
current program on all eight streams from their inherited versions.
Use the first two pools in each stream for proposing and the rest for
checking. Do not reuse any pool. The submitted replacement becomes the
next program only after validation. Writer programs revise the policy
for gathering evidence, constructing changes and choosing which version
to keep. Decisions inside a program control ranker inheritance. Program
replacement itself follows a fixed validity test. The fifth window is
unused. These development waves are distinct from checkpoints evaluated
on identical external episodes.

Run three independent starts of the submission procedure with common G0
and paired numerical seeds within each line. At each of four rounds
request one replacement per line in each of three arms. In the linked arm
two sampled labels are returned in the correct order. The shuffled arm
independently randomizes the order of the two returned labels in each
pool before computing any downstream state. This removes some associations
and preserves the sampled number of hits. The blind writer receives
only its parent. Its ranker still operates on the actual sampled labels.
Each writer with feedback sees the current wave of numerical summaries
and the previous program. No test articles or text are sent.
No branch observes any other's results.

The local Codex CLI requests gpt-6.3-astra with ultra effort, tools
disabled. Each slot permits one call of up to 720 seconds, with the same
schema and expression limits. Three simultaneous calls per batch use
rotating arm and line assignments. The 36 opportunities have equal
ceilings. Count tokens, elapsed seconds, unavailable telemetry, delivery
errors, reconnections and invalid programs. Keep the previous program on
a nonfatal failure without retry. Stop new calls on a declared runtime
or integrity error. Require complete valid delivery for a positive
multi-generation claim.

## External evaluation

Use eight fixed seed replicates 0 through 7 per episode. Repeat all
comparisons on the same episodes. Seed replicates and program lines do
not count as independent articles or episodes. Each stage in an episode
starts with a seed independent of all earlier label choices, shared
across programs. Use integer seeds 800000 + 100*episode + 2*replicate
and the next integer for the second stage (episodes numbered from zero).

The first four support pools run G0 (two for proposing, two for checking)
to provide a common inherited target with an actual predecessor when
available. The next six pools run the evaluated checkpoint, three for
proposing and three for checking. No test outcome is returned to any
program. Each path acquires exactly 20 support labels. Evaluate the
resulting ranker on the same four subsequent test pools. Report hits
per two positions averaged over pools, replicates and lines within
episode, then equally over episodes. Count hits during information
acquisition separately. Report the joint utility of support and test
reading positions as a sensitivity analysis.

Let V(i,j) be the test yield after running program i to acquire a history
in the second stage and applying the edit and gate of program j to
that exact history, including the probabilities actually used. Recompute
the offer and all gains of j. Do not resample checks when replaying.
The origin program can change which offer its check sampler examines.
The contrast for histories therefore includes interactions with that
originating offer. A separate live intervention replaces only the G4
sampling expression by G0 or uniform sampling while allowing the gate
and offer to respond to the new history.

For each checkpoint g report the following quantities:

* V(g,g), the full adapted score, and V(0,g)-V(0,0), how much better
  the new updater uses the same sampled history.
* V(g,0)-V(0,0), what the new history adds using the initial updater,
  and V(g,g)-V(g,0)-V(0,g)+V(0,0), the interaction.
* The advantage of V(0,g) over independently swapping each pair of
  observed labels on the G0 history with probability one half, using
  the same swaps across all programs. This value depends on the
  informativeness of label order.
* Test gain from accepting all offers, always holding, reverting whenever
  available and retaining both offers but disabling reversion, on
  identical actual linked histories. Count adoptions and reversions
  strictly worse than holding, holds despite a better alternative and
  full missed value against the best available action. A disabled action
  cannot demonstrate correct timing.
* To isolate the gate, apply each linked gate to the G0 offer, G0
  inherited state and G0 observations. To measure the complete two-stage
  trajectory also run each linked program from the original start for
  both stages, inheriting its actual first decision.

Include each single-column ranker, equal weights, a supervised combiner
and the incumbent as comparators. A fixed supervised procedure uses the
same actual G0 second-stage six sampled pools, total centered rank
associations over both phases and direct normalization of their positive
parts to 120, retaining the common incumbent if no column has support.
Fixed rankers need no labels. Evaluate on identical test pools and do not
credit them additional test reads.

## Claims and failure criteria

Use 20,000 paired bootstrap draws of 32 whole episodes with replacement,
Python Random(731127). Use order statistics 500 and 19499 (zero indexed)
for marginal 95% intervals. Keep the same draws for all contrasts.
Also report per-line effects and leave-one-episode-out sensitivity.
Episodes may share journals, topics or collection biases. No population
claim follows from this one source.

Require all relevant lower bounds to be strictly positive for each
positive claim. For sustained decision improvement require four successive
V(g,g) gains, a G4 advantage over G0, both writer controls at G4, each
fixed comparator, both original and uniform live samplers, and the
both-stage G0 trajectory.
Compare both-stage runs to both-stage G0 for the trajectory contrast.
For improved ability to use feedback require strictly improving V(0,g)
at each step, positive G4 superiority over both control updaters given
the G0 history and positive and increasing advantage from preserving
observed label order at all four steps. For better information acquisition
require positive V(4,0)-V(0,0) and improved combined support and test
utility against G0. For timing require G4 to beat the identical-offer G0
gate, forced adoption, hold, available rollback and disabled rollback,
with strict reductions in all three mean error costs and regret from G0.
Require actual uses of each action including beneficial reversions.
Report uncertainty even on failures. A joint result requires all claims
and valid delivery. This internal protocol tests a specific transfer,
not general scientific reasoning, weight learning, independent external
replication or an intervention on a protein.
