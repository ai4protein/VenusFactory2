# Testing successive revisions of a decision rule

The experiment asks whether feedback improves both learning from new
examples and judgment about the next revision. The outcome is the rank
of the correct publication title among twelve candidate titles, given
the indexed headings of one article. This is a historical record linkage
problem in a corpus of protein literature. Its scope is narrower than
the evaluation of new scientific hypotheses.

The [decision protocol](../journal-transfer/DECISIONS.md) preceded the
first writing request. It incorporates the [estimands](../citation-feedback/ANALYSIS.md),
[eligibility and roles](../journal-transfer/WRITERS.md),
[approval paths](../citation-feedback/GOVERNANCE.md) and
[successor comparisons](../citation-handoff/SUCCESSOR.md).
The implementation and [calendar sensitivity check](STRATA.md)
were developed during writing using fabricated data. They must be
committed before the release of any target observation. The code
does not contact a model provider or install a rule in a service.

## What is compared

An author starts from a common program and may propose new expressions
for partition, credit, weight, choice and approval. The first three
control the update of memory, the fourth selects a retrieval method and
the fifth judges revisions of the whole program. The [bounded language](../citation-feedback/MEMORY.md)
and underlying pooling mechanisms stay fixed. Treat the ability to
modify this finite language as a specific experimental intervention.

Eight blocks each contain three author histories. Each history receives
its own linked consequences, cyclically reassigned consequences or
an equally shaped empty history. Each writing opportunity allows one
turn under the same time limit. The realized token counts can differ.
A failed proposal consumes its slot. For direct assessment, carry the
last valid submission. On the actual path the incumbent retains control
when the proposed program is missing or identical to the incumbent.
The first cohort must pass the original delivery and metering checks.
A fifth cohort is conditional on this first decision. Its disposition
determines the admissible scope independently of late outcomes.

### Choices before scoring

After checking the two archives, release the 24 adaptation journals
and the first twelve positions for each of the 137 target journals.
The four calibration batches contain six journals each. Every decision
in a batch precedes its update. Only completed adaptation batches may
change memory. Fit the conventional model on the original twenty
journals once and use the frozen coefficients at all later stages.

* On each target, the first four positions of panel A determine which
  of two initial methods is kept. An initial tie retains the first.
  A new method and, when displaced, the first method are legal
  alternatives. The next four positions supply the audit. Use all
  24 prespecified triples in each journal.
* Evaluate each submitted program with aligned, empty or reassigned
  adaptation memory. At this level reassignment rotates the later
  outcome vectors within each adaptation batch. Method identities
  stay fixed. This operation is distinct from changing the history
  used to write a program.
* For common approval, use the first two positions of panel B as
  separate origin and audit anchors. Use the held triples of the eight
  reference selectors. Each selector makes 24 choices on the primary
  retrieval task. Its four coordinates at one anchor average the scores
  of the four groups of six choices. These coordinates are dependent.
* For succession, all versions make their retrieval choices before
  the first B anchor. On turn g, the incumbent alone scores the offer
  and the actual predecessor, if available. Origin is the anchor of
  the incumbent's installation or the first anchor for the root.
  Audit is anchor g. Keep the best legal score with ties resolved in
  the order keep, install, restore. An entry still on the stack cannot
  be installed again. Restoring a predecessor restores its original
  reference time. Each comparator maintains its own stack.
* Use a distinct fifth B anchor only when the teaching and delivery
  checks authorize five turns. Hold the native prefix, offer and legal
  options fixed while substituting judges. Apply both G3 and G4
  approval rules from each writing history to all three source
  opportunities within the same block. An exposed native G4 judgment
  must agree with the corresponding forced G4 action. The four-turn
  prefix must remain unchanged when the extra anchor is removed.

Keep four B positions per journal sealed throughout choice construction.
The [primary implementation](eval_paths.py) receives target observations
with the outcome matrices removed before ranking. A new process receives
only a numerical packet, the typed draft histories, control records and
evaluation source. It cannot read any design shards, original choices,
source identities or outcomes. It must reproduce the digest of all
nineteen choice files together. A [separate evaluator](eval_alt_policy.py)
uses scaled rational arithmetic and a second [path implementation](eval_alt_paths.py)
to check the menus, calibration, predictions, rival ratings, alternate
histories, omissions and counterfactual choices. Reconcile the
pre-outcome exposure counts with both evaluations.

### Effects and uncertainty

Let Y, C and R denote held-out mean reciprocal rank after aligned,
empty and reassigned adaptation. Let L = Y - C and H = Y - R. A rise
in L can accompany poorer performance with empty memory. Interpret L
alongside Y, C and H. S measures common approval and P measures the
utility of the installed version after the decision. A submitted
improvement can have little influence on P if its author never gains
control.

Average the four held queries across 24 retrieval decisions, preserving
all ties. For S average a further 24 selector choices. Keep query scores
in integer millionths and use a common denominator of 2,304,000,000
per journal and block. The first 53 comparisons use G0 through G4.
They comprise 19 learning, 18 judgment and 16 adjacent-generation
effects. Include the first step and every later step. The G1 to G4
contrasts separate the first act of writing from subsequent improvement.

When G5 is eligible, compute four additional contrasts. D averages the
G4 minus G3 change in judge utility over all three sources. Compare
D for matched feedback with zero and with each of its two authoring
controls. T measures the same-source difference on the matched native
path where G4 is incumbent and assigns zero elsewhere. Normalize
these four contrasts by three times the primary denominator, including
a factor of three in the numerator of T. Show the ordinary native gain
over keeping separately. Report the proportion exposed and the fraction
both exposed and changing action before outcome disclosure. The latter
bounds the absolute population effect of T. If exposure is zero,
the exposed-only effect is undefined.

Use the [fixed family](../linkage-scale/scale_effects.py) with a
one-sided tail of 0.05 / 57 even when only 53 contrasts are estimable.
Draw 50,000 paired samples using seed 729053. Each draw samples eight
writer blocks and then the target components with replacement. Retain
the journal, writer and product resamples. Require positive adjusted
lower endpoints in all three analyses, six positive block means and
positive means after every single deletion. The G4 learning benefit,
its G1 to G4 change, and G0 to G4 changes in Y, S and P must each
reach 0.005. Report whether D and T reach 0.005 separately. Keep the
first four generations' verdict independent of the fifth. No subgroup,
alternative outcome or selected checkpoint can rescue an unsupported
joint conclusion.

The [second ranking calculation](eval_alt_ranks.py) reconstructs
the tied ranks and seals from the numerical design and individual
openings. The [second summation](eval_alt_values.py) expands each
approval into the particular retrieval methods used. The [second
sampling calculation](eval_alt_sampling.py) recomputes the paired
draws, tails, signs, single deletions and decisions. A discrepancy
precludes interpretation. Shared training data and a single provider
limit generalization. With eight writer blocks these extreme resampling
tails have limited precision.

## Descriptive checks

* **Decision errors.** For every direct choice, common approval,
  installed retrieval choice and native review, retain the realized
  utility, gain relative to keeping and loss relative to the best legal
  alternative. Count strictly positive losses and losses of at least
  0.005 separately. An installation or restoration may be suboptimal
  while still improving on keeping. For declined revisions report
  superior offers, superior predecessors and the overlap. Use all
  assigned slots, tabulate unavailable decisions and ties, and give
  the numbers of contributing journals, blocks and different actors.
* **Declared aims.** Compare each valid proposal to its incoming draft
  and to the proposed program with the declared component reset. For
  a named decision type use the negative regret of that action divided
  by all decisions and report action frequency. Require improvement
  against both references for descriptive directional agreement.
* **Change from G2 to G3.** Cross each generation's update expressions
  with the other generation's choice expression. For each quantity,
  the update contribution averages the gain from swapping updates at
  each of the two fixed choices. Average the two corresponding changes
  of choice in the same way. They sum to the full change. Also report
  the change in the active version as potential installation gain plus
  additional restoration gain less local regret. Compare G2 and G3
  judges at identical native opportunities on turns three and four.
* **Evidence and memory.** Hold the origin fixed and substitute the
  original A1 panel, the cyclic successor's second A panel or the first
  B panel for A2. The last variant is used only for retrieval. Repeat
  the retrieval comparison on disjoint method triples. For reverse
  lookup, rank the four heading sets against each correct title and
  repeat direct adaptation and selection. Also report reverse lookup,
  top one, top five and pairwise recovery on the original selections.
  Give all fixed selectors and individual rankers. Selection of a
  single best method in hindsight is descriptive.
* **Omitted mistakes.** For each G4 draft replay each batch while
  excluding updates for costly keeps, installations or restorations
  in turn. Identify these by the action actually taken and regret at
  least 0.005 in that replay. Compare with removing the same number
  from the original batch roster, in the SHA-256 order of the
  canonical array containing `journal-transfer`, `omission`, the
  zero-based batch, journal and slot. Each replay decides using its
  own state. Counts match, information and later mistakes may differ.
* **Authority and context.** For G5 hold the source fixed, replace only
  the audit by the original installation anchor or a cyclic donor's
  fifth anchor, and compare judgments on the author's own and the two
  other sources. Check the [two identity partitions](STRATA.md). A
  publisher identifier is unavailable in the authorized projection.
  Report all attempted calls, including any fifth wave excluded from
  the scientific analysis. Missing counters stay unknown.

## Reproduction and custody

Run the Python programs from this directory in a clean checkout with
the existing relative paths. The test and scoring programs require
NumPy for integer resampling. The remaining numerical and isolation
programs use the standard library. Use `python -B -W error -m unittest
discover` for the unit suite. The optional in-memory simulations
`python -B eval_rehearsal.py --four` and
`python -B eval_rehearsal.py --five` exercise both full sizes and
50,000 draws without storing any simulated study result.
`python -B eval_isolation.py --sandbox-test` checks the input guard
on synthetic data.

All numerical deposits listed below reside in
[the study directory](../journal-transfer/). Each command consumes
the SHA-256 digest of the specified file, including its final LF.
The release stages require local custody. Use the verification
commands on an existing archive. Keep the publication order in
version control. A failed eligibility or integrity check ends the
affected procedure. Do not retry spent writer slots. A missing
downstream file after a stop denotes an unperformed stage.

| Stage | Program and arguments | Required digest | Result |
|---|---|---|---|
| Registration | `eval_journal.py --freeze` | None | Check both archives and store `evaluation.lock` |
| Support | `eval_journal.py --support` | `evaluation.lock` | Authorized openings, `late_packet.json`, `resources.json`, `support.lock` |
| Decisions | `eval_journal.py --actions` | `support.lock` | Menus, choices, ratings, omissions, authority, `actions.json` |
| Input removal | `eval_isolation.py --stripped` | `actions.json` | Recompute all nineteen files in memory and store `stripped.lock` |
| Independent actions | `eval_isolation.py --reference` | `actions.json` | Rebuild all actions and store `actions.lock` |
| Terminal opening | `eval_journal.py --terminal` | `actions.lock` | Verify the commitments and store `test.json` and `terminal.lock` |
| Outcomes | `eval_scoring.py --score` | `terminal.lock` | Reconstruct all prices, resamples and reports, then store `outcomes.json` |

Check the registration with `eval_journal.py --registration`. For
support, decisions, input removal and independent actions append
`-check` to the respective flag and supply the same digest.
`eval_journal.py --verify-actions` takes the digest of `actions.lock`.
`eval_scoring.py --check` takes the digest of `terminal.lock` and
recomputes every outcome file. The [identity projection](eval_strata.py)
can be verified with `--check` or reconstructed by a custodian with
`--recheck`. The protections test local information flow and file
consistency. No independent institution holds the private openings.

### Reading the deposits

* `menus.jsonl` gives the ordered retrieval methods, the selector
  challenges and the ten comparator choices. In `choices_b.jsonl`,
  b is the zero-based block. Each 24-character string contains actions
  in slot order. Digits 0, 1 and 2 denote keep, install and restore.
  A native review stores the acting submission, its predecessor or
  null, the action, the resulting submission and its score vector.
  A missing vector indicates a failed or repeated proposal. Null
  in the second entry masks an unavailable installation. The
  suppression control retains all scores but excludes restoration.
  `ratings_b.jsonl` gives the alternative scores for the adapted and
  common approval choices. The unlisted keeper has score zero.
* `omissions.json` stores excluded indices in each calibration batch,
  first targeted and then hash matched. `authority.json` reports
  availability, exposure and discordance before scoring. Its absolute
  bound is a numerator and denominator over all assignments.
* `ranks.json` contains the tied query utilities. `utilities_b.jsonl`
  gives all journal-level sums. `points.jsonl` contains every paired
  contrast. `estimates.json` contains the three sets of intervals,
  the contrast decisions and the joint tests. Interval endpoints are
  pairs of integers representing exact fractions. `deletions.json`
  retains block and journal sensitivity. `subgroups.json` reports
  the two partitions and their intersection.
* `descriptive.json` gives trajectories and mechanisms. Entries with
  `twice`, `sum_others` or `sum_all` include their denominator
  multipliers of two, two and three. A block contribution uses one
  eighth of its reported denominator. A single journal deletion uses
  136/137 of that denominator. In `terminal_errors.json`, sparse
  event counters omit zero entries. Units and blocks count distinct
  sources with a positive event count. Frequencies use the assigned
  slot count. Utility numerators use the full stated denominator.
  `claims.json`, `omission.json`, `fixed.json` and `exposure.json`
  give declaration, omission, baseline and fifth-turn summaries.
* `resources.json` includes all authoring attempts, with failure
  records, confirmation fields and counter distributions by wave,
  arm and delivery status. The measured subset of a missing field
  cannot stand in for the full total. Request durations can overlap.
  Reasoning and cache counters describe parts of other reported totals.
  The original private messages and exact launch environment are
  excluded from the typed archive.
