# How feedback changes a draft

The [decision problem](ADMISSION.md) concerns the version history of an
indexed preprint. The [analysis](HYPOTHESES.md) tests whether later drafts
can make more use of earlier observations and make better choices about
proposed changes. No writer has access to preprint text or to target
outcomes. All work takes place outside the live service.

## Six functions

For each draft the requested writer can replace all six numerical
expressions. The first sets a probability relative to the basic logistic
fit. The second can correct it using the errors of the same initial
forecast on earlier examples. Two functions score installing a new draft
and returning to the previous incumbent. A fifth assigns credit after a
choice, and the last selects cases for the next report. See the
[complete instructions](writer.md), [bounded polynomial grammar](../../../src/agent/scientist/evidence_lab/audit_policy.py)
and [probability calculation](../../../src/agent/scientist/evidence_lab/forecast_review.py).
The interpreter accepts coefficients and up to second-order interactions.
A response cannot provide executable code.

The [reviewer](../../../src/agent/scientist/evidence_lab/dated_review.py)
starts with zero credit for installations and returns. At each of four
choices, keeping scores zero. Ignore unavailable actions. The largest
score wins. Keep breaks ties, followed by install, then return. Returning
removes the incumbent and restores its predecessor. A rejected proposal
never joins the stack. With common options, the reviewer's recommendation
affects its own credit. The minimum prefix loss selector determines the
next options. In succession, installing a version also transfers reviewing
authority to it. At each subsequent choice the incumbent recomputes credit
using its own update and all earlier realized choices in the episode.

The first three choices concern support papers two to four. For each
available alternative the update sees its realized saving relative to
keeping and relative to the choice made. A harmful enacted change gives
a negative signal. An unchosen action that would outperform the actual
choice receives a positive one. Missing options keep their credit.
Both updates use the same previous state. The fourth choice concerns a
fresh paper. Its outcome can enter a teaching report only after prediction.
The report counts harm or missed opportunity at a loss difference of at
least 0.001. The within-episode update uses the sign of any such difference.

## What changes between histories

Use the four molecular biology waves in chronological order. Every history in
a block receives the same first draft. Before G2 through G5 the newly
completed wave is evaluated using that history's earlier proposals.
The common path grades the last effective reviewer. The teaching
succession starts with the expert reference and offers all earlier drafts
in order, with the newest slot at choice four. Earlier unoccupied slots
come first. An invalid proposal leaves an empty slot, through which return
can remain available. The evaluation succession starts with G1.

| History | Current draft report | Comparison on the same wave | Grades |
| --- | --- | --- | --- |
| Matched | Yes | All earlier effective drafts | Correctly aligned |
| Ordinary | Yes | None | Correctly aligned |
| Displaced | Yes | All earlier effective drafts | Rotated within wave |
| Withheld | None | None | None |

Keep the same fitting summary and earlier proposals within each history.
In the first three histories retain compact versions of each earlier
report. These contain original counts, losses and regret. Each report
concerns the wave available at that time. The extra comparison is only
for the newest wave. Do not repeat matched tables, examples or signal
moments from older reports. The withheld group retains the proposals
but receives no grading data. Compute and hash the same replay paths
there to allow independent checks.

For the ordinary report, [evaluate the latest draft](../assessment-changes/feedback.py)
on fresh cases. Show the losses of the fixed, cold and adapted forecasts,
credit signals and errors for both paths. Use that draft's selection
function to score every available terminal alternative. Take the maximum
per target, then the top eight examples across targets. Break ties using
the inherited SHA-256 convention on the compact JSON array containing
`edition33`, `example`, the zero-based teaching target index, path (zero
for common, one for succession) and alternative (one for installation,
two for return). Use only this wave for selection.

For displacement, rotate the **terminal teaching labels only** after
recording the decisions. The offset is one plus the SHA-256 integer
of the compact JSON array [`edition33`, `rotation`, block number, new
generation] modulo the wave size minus one. Apply it to the row number
modulo wave size. This retains the event count, displaces every index and
may leave a binary value unchanged. Every draft and every choice within a
row gets the same rotated label. These two inherited hash prefixes match
the earlier interpreter. No earlier paper, response or prediction is
part of the new sample.

For the [matched comparison](../../../src/agent/scientist/evidence_lab/forecast_feedback.py),
start every effective draft with empty memory. Present identical options
and examples. Grade the uncorrected and corrected probabilities, recover
the two components of the change in squared error and compare advice
with and without credit. For the latest draft against G1 and the preceding
one, count errors removed and introduced separately. Include all nine
choice transitions, even identical choices or changes with zero saving.
Show the mean contribution of each transition and each kind of error
over all cases. The G2 comparison contains just one draft.

## Opportunities, costs and failure handling

Use nine writing blocks and five generations. Allocate nine G1 slots
and 36 slots at each of the four subsequent stages. The resulting 153
requests give each history 45 opportunities including shared starts.
The [schedule](routing.py) puts the matched and ordinary continuations
of a block in the same trio, rotating the other two conditions and
running the remaining controls together. Each condition occupies each
launch position three times per generation. A block represents separate
requests. It is not a service seed. Launch order does not fix time of
completion.

Request the local Codex client with model `gpt-6.3-astra` and reasoning
effort `ultra`. The same ceilings apply to every single-turn assignment.
Allow 1,200 seconds, 24,000 ASCII input bytes and 8,000 reply characters.
No external tools, web search, memory reading, delegated calls or second
turns. Reuse the previously locked client only after checking its version,
executable, restrictions and argument list. The coordinator validates
the numerical packet before issuing it. Its file audit hook is a Python
control, not an operating system boundary.

Record input and output tokens, cached input and reasoning subsets, total
and its source, elapsed seconds, reconnects, issues, status and reported
price where available. Count shared requests once. Report actual differences
between histories and any separate confirmation of the requested settings.
Equal ceilings do not imply equal consumption. Do not estimate missing
costs or substitute a different client.

Require independent numerical reconstruction of the reports and a complete
synthetic rehearsal before the first request. Reserve each trio durably
before launch. An invalid expression consumes its slot. The standalone
forecaster and adviser retain the last valid draft or fall back to the
reference. Stop on interrupted delivery, an unexpected tool event,
an unaccounted attempt, missing total usage or inconsistent receipts.
Never reissue a reserved request. Retain failed records and mark unissued
slots. After incomplete writing keep the final outcomes closed. With
complete histories, record all predictions and decisions and check them
with a second interpreter before opening target labels.
