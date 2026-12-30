# Writing and testing revised decision rules

Each history has one incoming rule, a record of its own submissions
and the reports available before its next revision. The first four
requests use [these instructions](instructions.txt). Only an eligible
history cohort can receive the [fifth request](fifth.txt). No individual
history can be added or dropped based on performance. All schedules,
outcome measures and eligibility tests follow the [decision plan](DECISIONS.md).

## What the writer can change

The writer proposes five expressions for each revision. Two specify
the sign and weight of the evidence learned after an error. A third
partitions decisions for sharing this evidence. The other two rank
the available actions and judge proposed successors. See the [memory
equations](../citation-feedback/MEMORY.md) and [authority
rules](../citation-feedback/GOVERNANCE.md). The symbols and their
timing are fixed. Only expressions in the bounded language can run.

During teaching, each new evaluation starts a fresh copy of the
incoming program. It learns on four groups of four journals, then
makes decisions in 80 further journals. In the matched history, a
decision and its consequences refer to the same journal. In the
reassigned history, the next journal supplies the consequences,
including in the report. The absent history receives placeholders.
A writer sees only its own history. An invalid submission occupies
its slot and leaves the preceding draft in place. The next writer
can revise the draft even if it never became the governing program.

A new draft can gain by changing its initial preferences. An increase
in the value of learning requires an additional comparison with copies
of the same draft given no feedback or reassigned feedback. Both the retrieval and the
approval decisions are judged against outcomes withheld at decision
time. Descriptive reports from a teaching wave do not
estimate performance on the reserved targets.

## Authorization and records

The two cohorts use the same [delivery system](../citation-handoff/LOG.md)
and [slot order](../citation-handoff/transfer_study.py) as the earlier
experiment. The receipt directories and input digests are distinct.
The labels `transfer` and `successor` identify the first four waves and
the fifth wave within this study. The programs, answers and reports
of previous studies are unavailable to these writers.

1. Verify the numerical manifest, independent reconstruction and
   [capacity calculation](scale_capacity.py). Stop if either level is
   ineligible. Require all 320 early assessment journals. Before any
   request, `scale_author.py --freeze` checks the environment and records
   digests of the sources, prompts and numerical inputs along with
   the per-slot budget. Use
   `--author` with the resulting digest only after checking this record.
2. In each of 32 batches, submit the three requests concurrently to
   local Codex. Each requests gpt-6.3-astra at ultra effort and has
   a 1,200-second time limit. A transport interruption in one invocation
   is recorded separately from a new request. No submission can be
   retried. A partial batch cannot be replayed as a fresh batch.
   Proposals, errors, explicit or reconstructed totals, model and
   effort confirmations, and the complete sequence of events stay
   with their assigned slots. Missing counts remain missing.
3. Use `--private` to reconstruct every prompt from the teaching
   arrays, check the stored response against it and repeat the entire
   sequence. Use `--export` for the typed projections, then `--check`
   to repeat the public calculation. The raw requests and responses
   stay local. Check the delivery gate in the public archive. All
   three histories must meet the validity minima. The entire cohort
   must pass metering and integrity checks.
4. Only a passing archive can authorize
   `scale_teacher.py --disclose` with the exact archive digest.
   This step opens the 1,536 teaching positions of components 404 to
   499. Use `--prepare` to verify the grant. Reuse the original
   retrieval coefficients and all four earlier submissions and
   reports from the same history. Apply the same procedure with
   `--author` and the grant digest for eight additional batches.
   Verify and export this cohort separately. The fifth teaching
   positions and the fifth approval anchor of the reserved targets
   are different sets of queries.
5. Neither authoring program reads the reserved support, additional
   approval anchors or terminal outcomes. These openings require a
   separate evaluation plan and a verified archive. The unused
   positions stay closed. The template tests use synthetic inputs
   and a local stub. They never submit requests.

The number of opportunities is controlled. Token consumption, generation
time and provider behavior are observations. A reported setting is
distinguished from a runtime confirmation. An incomplete total for a
single slot precludes reporting a full cohort total. Record the sum
on measured slots and the missing count separately.

## Event integrity

One invocation can report the same counters in several fields of one
turn. This is different from observing two starts or two completions.
The [original meter](../bibliography-review/metering.py) reconciles
numeric fields and the [reader](../version-links/delivery.py) labels
irregular event sequences. Matching counts cannot resolve a duplicated
turn. The issue codes must survive export even when the counts agree.

For this cohort, an ambiguous turn or event stream prevents authorization
at either stage. This includes duplicate turns, malformed or additional
completion events, unexpected messages, missing starts, invalid threads,
unreadable events and incomplete event capture. Treat an unknown issue
the same way. A marked transport reconnect during a single turn remains
an observation about that request. A timeout, failed CLI return or
missing completion can leave only a partial record. An oversized or
malformed reply consumes one opportunity. All these cases remain subject
to the original metering, delivery and integrity requirements. Identical
token totals never waive a failed integrity check.

The response reader limits the entire JSON answer to 8,000 characters
in addition to the limits on individual expressions in the prompts.
It retains the text only on successful delivery. An invalid expression
can therefore have a retained answer. A failed delivery with an answer
can have just its length and digest. A missing answer can have neither.
Keep all existing receipts, problems, failed reservations and available
counts. Never infer missing counters or include an incomplete sum as
the cost of a whole cohort.

Verification of an archive authenticates its recorded disposition.
An ineligible archive can pass verification. Authorization additionally
requires affirmative eligibility. A fifth cohort that falls short of
the prespecified delivery or metering minima alone cannot supply a
fifth-round estimate. An unresolved integrity failure blocks evaluation
of both cohorts. Both archives must be complete and verified before
the first support opening. An interrupted or incomplete set of records
does not authorize a fallback analysis.
