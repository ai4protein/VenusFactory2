# Can an incumbent judge improve the rule that succeeds it?

## Decisions and evidence

An author writes a pair of bounded programs. The reviewer chooses
among keeping, installing and restoring a prediction program on each
menu. The gate chooses among keeping, installing and restoring the
reviewer and gate together, once per journal and revision. This second
decision changes who judges the next offer. The
[stack](../../../src/agent/scientist/evidence_lab/reviewer_history.py)
is local to a journal and author line. The current gate alone chooses.
A new gate first acts on a subsequent offer. A restoration pops the
latest installed version. Preserve all offers and decisions even if a
revision fails to run, is declined or is later reversed.

We use only bibliographic index predictions. No tasks involve
biological intervention. Retain the two flags, fitted support prior,
program menus, chronology, handling of ties and terminal losses in
[the earlier evaluation](../program-review/design.md). Each program
decision covers 48 forecasts. Development uses only the original
108 journals in four waves of 27 with 18 menus per journal. The
[194 reserved journals](../reviewer-transfer/assignment.md) are for
a single independent test on nine menus. Use the original assignment
and title fitting within each period. No reallocation or use of the
released 197 test journals for authoring or validation. These are new
articles within related journal families. All flags are retrospective.

The gate must receive evidence about the reviewer without observing
any terminal label. On audit articles 13 to 16 leave out one entire
article at a time, including both flags. For each menu compute its two
audit gains, paired standard errors and win proportions on the other
three. Keep both forecast displacement features on papers 17 to 20
unchanged. Choose the prediction program on these reduced inputs.
Evaluate its audit loss only on the omitted article. Forecasts of the
underlying programs do not require the audit labels. Repeat for
each candidate reviewer and all four omissions. This proxy measures
choice with three audit articles. The actual reviewer uses four.
Folds share training examples. Their dispersion describes variation
in scores and cannot be used as an inferential standard error.

For each competing version, first offered then previous, measure

1. Mean reduction in held-out audit loss against the current reviewer.
2. Sample standard deviation of four paired reductions divided by two.
3. Fraction of articles on which the paired reduction is positive.
4. Fraction of full-audit menu choices that differ from the current rule.
5. Change in the fraction of non-keep choices on those menus.

Average over all menus and predictions in a fold. Interleave the two
challengers for each statistic, with zeros for a missing predecessor.
All features use signed millionths with ties to even. Reuse the
[bounded expression language](../../../src/agent/scientist/evidence_lab/program_judge.py)
for both roles. Compute the loss of every available alternative even
when declined. A keep incurs missed benefit if another choice would
have improved terminal loss. An installation or restoration incurs
harm if keeping would have been better. Also report regret against
the best legally available action. Count ties, unavailability,
missing and repeated submissions separately.

## Two evaluations of the same submissions

The primary gate comparison uses a common challenge. Hold the
incumbent reviewer at the raw audit winner and its predecessor at the
gain less one paired standard error. Give each gate a common set of
offers from *other* author blocks. Use all three arms and all four
proposal generations outside the focal block in every comparison.
A submitted reviewer equal to the incumbent or predecessor offers no
distinct third reviewer. Record these and failed submissions as
no-change challenges for every gate, with zero incremental advantage.
This fixes the action set before exchanging gates. Compare every
submitted gate at G1 through G4 against G0 (highest proxy gain)
on the same challenges. Evaluate the quality of proposals separately
by always installing the proposed reviewer, using the previous
submission on a delivery failure. Cross gates and offers to quantify
how much of any difference in terminal loss is associated with each.

In the second evaluation, start every actual stack at the raw audit
winner for both reviewer and gate, with no predecessor. Replay the
four offered pairs in sequence. Compare against holding G0, installing
each available offer, using a fixed audit gate and using a fixed gate
that subtracts one estimated standard error. A fifth probe after G4
presents every eligible external offer separately on a copy of the
resulting stack. This can reveal the value of installing a new gate
at the last step. Report conditional gains and decision counts even
when one of the actions is rarely available. Simulated shared
challenges and transitions of the native stack are different estimands.

## Development screen before authoring

Use the 36 archived submissions as probes with the same fixed
incumbent and predecessor on the four old development waves. These
probes predate this protocol. They are never fresh author lines.
Use the two terminal label assignments in the original development
panel. For the matched outcomes require at least eight distinct
journals per action where a probe makes it uniquely best by at least
one unit of Brier reduction times 10,000. Also require eight journals
per action where the initial gate exhibits the corresponding error
of at least one unit. Require at least eight journals where rotating
outcomes changes the set of best actions on some probe. Demand exact
agreement with the archived lower-level scores and an independent
calculation of all leave-one-out inputs. A failed check stops the
corresponding design before model requests or use of reserved data.
Do not infer that a more powerful experiment is impossible.

The intended budget is eight author blocks of four generations with
three arms in every block. Each opportunity uses one local Codex
request for a joint proposal with gpt-6.3-astra and ultra effort.
Retain failures, reconnections, token counters and service version
evidence. Write the authoring and analysis details, including all
thresholds and stopping conditions, before any request. Matched,
reassigned and absent feedback share task specifications, initial
rules and opportunities. The counts do not guarantee equal token use.
Measure uncertainty across journals and author blocks. Never count
a repeated offer, menu, prediction or fold as an independent journal.
Neither a positive screen nor a transfer of archived rules establishes
self-improvement.
