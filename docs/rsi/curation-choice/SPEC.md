# Analysis commitment before any policy requests

[The original design](DESIGN.md) fixes article allocation and eligibility.
The development opportunity check has passed. The two unseen outcomes have
forecast commitments in screen.json. Only the 72 development pairs of loss
triples can supply feedback. A policy observes a screen and any previously
completed comparisons. No test paper updates a policy or its memory.

## Revisions

Use the frozen local single-attempt adapter. Three initial requests with
the same task and no examples start three lines. An invalid initial answer
uses the uncorrected screen for all its branches. The primary writer receives
one new 18-episode wave and its own parent decisions on that wave with
previously released memory. The wrong-pairing writer has the same inputs
after a single permutation of the three-dimensional follow-up vectors within
each wave. Use Random(480300 + 10*wave + line) on positions 0 to 17 in their
archived order, waves 1 to 4 and lines 0 to 2. Use this assignment for all
derived fields and subsequent feedback in that branch. The third writer gets
its own parent only. All revisions use the identical task description.
An invalid answer leaves its parent unchanged. A terminal delivery failure
halts subsequent batches as specified by the adapter. Reserve three jobs at
a time with arm index (line + turn + wave - 1) mod 3, turns 0 to 2. Never
choose a program by development or test performance after it is written.
Require 39 valid submissions with complete usage for a positive conclusion.

## Equal-opportunity comparisons

The primary comparison applies **all** generations and arms to the same
intact bank of 72 closed development examples. This includes G0. A change in
the supply of feedback cannot explain a warm G4 versus warm G0 contrast.
Also apply all programs with empty memory, with the first 18 examples and
with the prefix then available to their own branch (empty for unaided).
A realigned bank given to the mispaired writer at evaluation isolates the
effect of writing. Separately perturb the bank at evaluation for the paired
writer, shuffling entire audit triples within each wave. Use 32 repetitions,
each with Random(490000 + 10*repeat + wave), repeat 0 to 31. Apply the same
shuffles at G0 and G4. Compare the average over all shuffles. Shuffling
preserves marginal means and changes conditional associations.

Use the interpreter in curation_gate.py. The screen winner defines the
stratum. e and f features separately encode harmful and missed changes under
the uncorrected screen. The writer also receives feedback on its own choices.
Actions are scored 0, adopt expression, revert expression with ties in that
order. For diagnostics, individually set the four conditional fields
(m,b,e,f) of one switch to zero. Separately suppress its entire feedback
channel (also g,u), keeping the other switch and the current screen unchanged.
Suppress e,f for both switches to test explicit use of regret. These are
functional ablations. The remaining fields can still encode correlated
information. Record actual changes of action in every comparison.

Compare with always holding, adopting or reverting, choosing the lowest
screen cost, highest global historical audit gain, highest within-winner
audit gain, and adding either global or within-winner mean residuals to
screen gains. Also include a smoothed audit predictor whose two gains are
(n*m+6*g)/(n+6). For all these methods tie priority is unchanged. Retain
each method because a fixed classifier or simple bias correction could
account for gains over a noisy four-paper screen.

## Estimation and decision

Weights are equal across lines, then episodes within a journal, then
journals. IAS uses equal weights over complete 12-paper blocks. Compute
mean Brier loss times 1,000 from the rounded audit values. A positive gain
means reference loss less evaluated loss. Secondary reading utility counts
relevant papers in two review positions. Record rates of each selected
action and strictly worse decisions, plus losses from selecting a harmful
switch versus holding and opportunities lost to a better switch. Report
misses as potentially overlapping. Report regret versus the lowest audit
loss available in the same episode.

Bootstrap clusters (ACT journal or IAS block), carrying all policies and
lines together. Use 20,000 paired draws, Python Random(615901) for ACT and
Random(615902) for IAS. Reuse draws for all comparisons on one collection.
Use sorted positions 500 and 19499 (zero based). Report pointwise intervals,
each line and the range on omitting one cluster. Intervals condition on
classifier fitting, the particular waves and programs. IAS has no journal
identifiers and its resampling does not establish independent sources.

Require positive lower bounds on both collections for each of these claims:

* **Decision quality.** Warm G4 of the real writer beats its warm G0, both
  warm G4 writer controls and each fixed comparator. Report the four
  successive changes. Require all four to improve for sustained improvement.
* **Learning to use feedback.** Let B(g) be empty loss minus intact loss
  at a fixed program generation g. Require B(4), B(4)-B(0), B(4)-B(2) and
  B(4) minus each control's B(4) to be positive. Require improved B at
  every step for sustained improvement of this capability. Require G4
  intact to beat the first wave alone and mean shuffled memory. Also
  require an increase since G0 in this last pairing advantage.
* **Attribution.** Require G4 to improve over removing each full channel
  and removing the explicit regret fields, with actual decisions changed.
  To support error reduction require decreased mean per-episode costs
  for harmful adoption, harmful reversion and missing each better alternative
  versus warm G0. A single positive comparison cannot establish the joint claim.

Count one joint success only if delivery, decision, sustained learning and
attribution criteria all pass. No positive claim based on selecting one
outcome, interval, or branch. Neither collection by itself represents the
population of future literature searches.
