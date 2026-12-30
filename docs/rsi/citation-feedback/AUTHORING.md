# Four revisions of a learning rule

## Intervention and hypotheses

The starting program, [expression language](MEMORY.md),
[retrieval task](OUTCOMES.md), [allocation](ALLOCATION.md),
[capacity conditions](CAPACITY.md) and [authority](GOVERNANCE.md)
precede authoring. Run only if both development checks pass.
Fix this protocol, the [analysis](ANALYSIS.md), the literal
[instructions](instructions.txt) and the code before the first request.
No late-period labels are used here.

Use eight author blocks, each containing three independent request
histories. Match initial state, deadline, interface, order of examples,
assessment size, experimental roles and number of calls. Arm assignment
is to an information condition. It does not identify the underlying
inference seed. Blocks share all development examples. The experiment
cannot quantify the variation that a new development sample would cause.

1. **Matched.** On each wave adapt the incoming draft using linked
   B2 results in the learning batches. Report its choices and outcomes
   on the separate assessment journals. Include its cold performance,
   control performance, role-specific errors and opportunity counts,
   audit calibration by role and signal band, and choices of the stack
   obtained by replaying the author's earlier proposals on this wave.
2. **Reassigned.** Rotate the B2 vectors by one journal within each
   learning batch and separately within the assessment set. Recompute
   the entire report, including fitted comparisons, from these assignments.
   Preserve all eight method values together and hold the earlier evidence
   fixed. The rotation removes the individual link, but can preserve
   differences between the methods. These writers do not receive the
   arm name or the permutation.
3. **Absent.** Supply the same fields filled with fixed-width zeros
   clearly identified as unavailable, without accessing a report for
   that writer. Preserve its own proposals and any null submissions.

Every request includes the writer's current draft, earlier proposals
and reports as of this generation. Previous reports describe previous
incoming programs on different samples. Writers cannot request another
evaluation or inspect examples, document features, other submissions,
late outcomes or prior unpublished prompts. No abstract, document title,
subject name, identifier or credential is an experimental input.
See [the summaries](experience.py) and [request code](write_rules.py).

A submission is a new program of five expressions. In the same request
the writer specifies one anticipated improvement over its incoming draft
and names one expression it expects to be responsible. Allowed predictions
are higher adapted MRR, a larger gain over cold, better common approval,
or a smaller contribution to regret from keeping, installing or restoring
at the method level. A stated mechanism is a testable proposal. It is
not itself evidence. Preserve even unchanged components, null and
repeated proposals, unsuccessful predictions and uninformative tests.
Do not choose, refine or rerun hypotheses based on late results.

## Resource and failure accounting

Schedule 32 batches in generation order, then blocks zero through
seven. Start the three histories together, cycling the order of
reservation by block plus zero-based generation. Start a separate
ephemeral local Codex CLI process for each request, in an empty
directory, requesting gpt-6.3-astra with ultra reasoning. Use the
[pinned adapter](../catalog-review/adapter.py) and
[meter](../bibliography-review/metering.py), with 720 seconds per
request, read-only sandbox, no user configuration, shell or subagents.
A tool invocation is a delivery failure. Require a structured reply of
seven strings, no more than 8,000 characters in total and no more than
2,400 characters per expression. Validate every field before use.
Measure actual input, cached input, output, reasoning output, total
and provenance of totals. Record reconnects, elapsed time, reported
CLI version and whether service events confirm the requested model
and effort. A missing value is unknown. Do not add cached input or
reasoning output a second time. This design matches opportunities
and evidence budgets. It cannot enforce equal computation or token use.

One reservation permits one invocation. A malformed or failed reply
uses its slot without replacement. Retain the previous direct draft
and pass a missing offer to the stack. A serious delivery error,
mismatched model or effort, integrity failure or incomplete reserved
batch stops dispatch. The [batch ledger](../reviewer-upgrades/batch_log.py)
can resume only at validated batch boundaries and cannot issue the same
slot twice. Retain private receipts and public projections, including
failure categories. For release require all 96 terminal receipts,
consistent input, output and total counts, at least 24 valid replies
per arm and at least four valid replies per arm in every generation.
Otherwise leave the late sample closed. Recheck the full prequential
request sequence and the grammar of every valid program before release.
