# Can an agent learn to reverse its own decisions?

This protocol follows the [allocation rules](SAMPLING.md). At design
time the workbook coding and fit counts are known. There are 376
development episodes in 63 journals and 534 calibration episodes in 61
journals. No development or calibration judgments have been consulted.
The [previous study](../screening-frame/variable/README.md) asked about
the precision of a future comparison. Here we measure actual gain and
loss patterns and test a new updater on the calibration partition only.

## Two distinct kinds of revision

Each episode starts with the fitted word ranker. After the first eight
judgments, install the character ranker if it earned strictly more hits
in its top two. Only this installation creates a return option. The
same initial decision is taken in all arms. This creates an endogenous
rather than randomly assigned opportunity to undo a revision.

The program generates weights for word, word-pair, character and logistic
word ranks using the first pool. Its weighted sum of Borda scores (7
best to 0 worst) defines a new candidate for the entire episode. Use
integer weights rounded half up and clipped to [0,16]. A zero mixture
or a mixture proportional to an installed or saved version cannot be
adopted. Break article ties by earlier position. From the feedback and
check judgments and the *ranks alone* on the terminal pool, score the
candidate and the last displaced version separately. Choose a positive
maximum, preferring adoption on a tie. Otherwise retain the current
version. Thus the program can change proposal generation, acceptance
and reversal logic. At G0 use weights one plus first-pool hits and
gate on the check-pool change in hits. Every episode resets.

A second stack holds complete programs across generations. The author
receives its current program and the last displaced one. It must propose
a revision, predict one measurable improvement on new journals, and
choose to install, keep or restore a program. Installing a syntactically
new program saves the parent. Restoring pops the stack. Keeping leaves
it unchanged. All valid but declined programs are saved for a matched
audit. An invalid delivery consumes a slot and retains the parent,
without counting as a deliberate refusal. No external automatic
selection of the best checkpoint. A syntactic change need not affect a
decision. Return to a previous expression by rewriting is not a stack
rollback. Compare selected, parent, proposal and available restore on
identical episodes, including changes in actual decisions and yield.

## Information and budgets

Use four development waves. Assign complete journals in descending
episode count to the least loaded wave (tie by fewer journals, then
lower index). Journal ties retain the allocation order. After each wave
request one program change per arm and line from local Codex with
gpt-6.3-astra and ultra reasoning. Three independently requested lines,
three arms and four waves give 36 slots. Rotate the three arms over
three parallel positions, one per line, in each wave. Each slot receives
720 seconds, one schema and one attempt. Preserve all unsuccessful
attempts, usage, missing telemetry and reconnects. No replacement,
price inference or provider substitution. Stop on a fatal delivery
violation. These budgets equalize opportunities, document exposure and
timeouts. Realized tokens can differ. Disable tools. Send only numerical
summaries and the bounded decision language.

* Linked feedback associates the completed wave's audited returns with
  the support features that preceded them. Give summaries of both
  chosen and forgone outcomes. Show paired comparisons with the current
  program's predecessor if available.
* Reassigned feedback starts with that arm's own decisions. Cyclically
  shift the entire vector of realized hits within each action and
  availability stratum in the wave. Preserve the action-specific counts,
  totals, error frequencies and option availability. Break the connection
  with the numerical conditions under which errors occurred. Report the
  number of actually changed vectors. This is a control for conditional
  information, not for every possible benefit of memory.
* Uninformed revisions see the program stack and identical task description
  without the numerical summaries. All three arms accrue the same audited
  costs. Every author sees only the latest wave and its stack. Do not
  show the calibration outcomes. No within-wave adaptation.

Full terminal audits are deliberate supervision costing six additional
judgments per episode. All controls have the same scoring service and
article pools. The historical association control matches the number
of model slots. Also compare with retaining the common current version,
each fixed ranker, the always-attainable mean of the four rankings,
the best single ranker determined on all development journals, and
ordinary supervised policy selection. For the latter use cumulative
completed waves, selecting the journal-mean leader in a fixed grid of
weight and threshold rules at each wave. These deterministic benchmarks
need no model calls. Do not equate their compute cost with that of the
model arms. Keep all development examples separate from calibration.

## Outcomes and interpretation

Lock every G0 through G4 program, failure and deterministic control before
opening calibration judgments. Assess all versions on every calibration
episode with no further feedback to the author. Count hits out of two.
Average within journal, then equally over journals. Average the three
lines for each journal before inference. The unit for uncertainty is a
journal, never a run or a line. Use four paired comparisons at the final
generation. Compare linked with reassigned, uninformed and ordinary
supervised selection. The fourth compares late with early improvement
increments, (G4-G2)/2 minus (G2-G0)/2 for linked. Report G4 minus G0,
the full trajectory, per-line variation, the individual G3 step,
and the result of swapping only the final proposal or gate into G0.
Use paired resampling of journals with 20,000 replications, fixed seed
72191 and percentile intervals at 98.75% per comparison. Intervals are
descriptive of the sampled journal mixture and conditional on these
trained lines. Also show the largest absolute leave-one-journal shift.
The resampling procedure cannot establish distribution-free coverage.

For every realized action report gains, ties, harms and costs versus
staying. A strict retention error occurs when an available alternative
beats staying. Also count missed opportunities when an unchosen switch
beats the executed decision. These diagnostics overlap. Measure regret
against the best available action within an episode. Report its menu
dependence. Report paired gain and loss distributions including two-hit
changes, journal dispersion, decision opportunity support and descriptive
within-journal dependence. For program revisions independently assess
the author's predicted change against the parent and compare the action
taken with the alternatives using later calibration journals. Program
decisions are few and correlated. Do not treat repeated scoring as
independent revision choices.

A rationale for an independent test would require all four lower
limits above zero, a linked G4 gain of at least 0.02 over G0 and no loss
to the best single ranker chosen on development. Additionally require
strictly positive G4 minus G0 in every linked line, and at least eight
different development journals exposing each kind of realized action
error to each linked line before the last revision. Require observations
of deliberate installation, refusal and stack restoration at program
level to argue all three decisions have been studied. These are necessary
screens only. Do not infer autonomous discovery, sustained improvement
or independent validation from a positive calibration result. The
incomplete source, model pretraining overlap, unequal natural opportunity
rates, finite number of authors, shared starting rule and historical
exclusions remain important limitations. Never open the evaluation
partition as an automatic consequence of a result here.
