# Authoring protocol

The [development screen](qualification.json) met the minimum
[criteria](design.md) across all 108 journals. The 36 probes contained
32 different expressions. The starting gate made a material erroneous
keep, installation or restoration in 14, 12 and 8 distinct journals.
The three actions were uniquely best by at least one unit on some
offer in 9, 29 and 9 journals. Rotating outcomes changed the optimal set
in 40 journals. No single wave met the pooled threshold. The evidence
for updating a gate is therefore sparse. The screen gives no estimate
of success on previously unobserved articles.

## What a writer can see

Eight blocks start with the same raw audit rules. In each block,
three writers receive respectively matched outcomes, reassigned
outcomes, or no outcome report. All see the specification and their
own last submitted pair. Authors propose both components, using four
bounded expressions and a single prespecified direction of intended
improvement. The latest submitted draft remains available to its
author even if no journal adopted it. Deployment in an offline journal
is controlled only by that journal's incumbent. We distinguish the
sequence of drafts from actual approvals.

In generation g, use development wave g. Carry forward the previous
submissions from that writer only. Evaluate the last draft reviewer
on all 18 menus and its gate on the common 36 archived probes from
the development screen. Evaluate its journal-specific stack from
the initial pair through all previous offers on this wave as well.
Report decision counts, opportunities, harmful actions, gains relative
to keeping and to the initial rule, and regret against the feasible
best. Subdivide the draft gate's decisions by action, raw audit
winner and whether any gain exceeds its uncertainty estimate. Include
cumulative reports from earlier generations. Each report uses only
the outcomes of its own wave. Both feedback arms receive the same
waves, menus and probes. Their drafts can make different errors. For reassignment rotate the
terminal article labels between journals as in the original development
set. Recompute the costs of all alternatives. No labels, program names,
article identifiers, titles, author identities, restrictions based on
later outcomes or held summaries are passed to a writer.

## Scheduling, failure and accounting

Use 32 batches in generation-major order. Within a generation use
block order 0 to 7. Each batch contains exactly three independent
requests, one per arm, rotating their submission order by block plus
zero-based generation. Each opportunity requests gpt-6.3-astra at
ultra effort through the local ephemeral Codex CLI in an empty
temporary directory. Disable tools. Use the [earlier adapter](../catalog-review/adapter.py)
with its 720-second timeout and 8,000-character response limit.
Each expression is a JSON string of at most 2,400 characters.
One answer per opportunity with no replacement. Record actual token
counts and reconnections separately, retaining failures and unknown
counters explicitly. The service may leave model identity and effort
unconfirmed. Equal numbers and timeout limits do not equalize token
use, cached input or running time.

An invalid expression or failed delivery consumes its slot. Retain
the prior draft and give the stack a missing offer. A submitted pair
identical to the current stack entry is a repeat. A version still on
the stack cannot be installed again. Do not filter failures, ties or
repetitions from reporting. Hard delivery or integrity failures halt
dispatch. Re-entry is only permitted at verified batch boundaries.
Never reissue a reserved request. Require all 96 terminal receipts
with valid usage for input, output and total, and at least 24 valid
submissions in each arm. In every generation and arm require at least
four valid submissions. Otherwise leave the reserved data closed.
Before test decisions, commit the authoring protocol, analysis code
and the receipt-validated proposals with all drafts reconstructed.
The analysis protocol must be committed before any model request.
