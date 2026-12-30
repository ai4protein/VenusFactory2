# Revision opportunities and the history intervention

Twelve writer blocks start with a common [initial program](CONTROL.md). Within a block a single G1 submission is shared by three histories. Each history receives four more independent one-turn opportunities, one at G2 through G5. The complete schedule has 12 + 12 × 3 × 4 = 156 physical calls and 36 histories. The G1 observations count once in the token total. Every history has five opportunities, including invalid responses. No result can trigger a retry, reserve writer or extra generation.

The first four batches each cover three successive blocks at G1. The later 48 batches use three simultaneous arms of the same block and revision. The starting block shifts by five between revisions. Submission order within a batch rotates with block and revision. Each arm occupies each position four times per later revision. Dispatch uses at most three local CLI sessions at a time. The [assignment code](proposal_book.py) validates the full batch of replies before appending to a history.

## Revision signal

An opportunity receives the [same instructions](instructions.txt), block tag, revision number, starting program, six fixed retrieval rules and their fitting means. It receives only its own earlier canonical submissions, with null marking failures, and its assigned reports. The [teaching procedure](teaching.py) uses wave t only after submission t and before t + 1, for t in 1 through 4. There is no sixth opportunity. Teaching journals never recur between waves. Raw article words, author names, article or journal identifiers, web content and terminal evaluation evidence are never included in the prompts.

For each wave, replay the prefix of the submitted history on the teaching journals. Record the latest succession step and the latest draft's decisions on the five common comparisons. Grade each choice by its selected method's mean reciprocal rank over the 12 final questions from that teaching journal. Compute direct draft scores and the effects of discarding or reassigning delayed feedback, using a first or fixed audit, choosing by fitting mean, and choosing by immediate value. Summarize all journals. The latest valid draft also orders teaching comparisons with its own select function. Retain up to four comparisons from distinct journals for each setting. Break ties by journal position, then turn, then alternative type. A digest of every complete trace permits replay of the opportunities omitted from the selected examples.

| Writing history | Information in a report |
|---|---|
| Matched | Grade a choice on the final panel of its own teaching journal. |
| Rotated | Keep the same pre-decision information and controls. Grade each available method on the final panel of the next teaching journal, wrapping within the wave. |
| Withheld | Run the same calculation and retain its digest. Supply an empty report to the writer. |

A rotation preserves each fixed rule's marginal distribution of held scores. It breaks their pairing with the decision context. The direct performance of a draft therefore remains informative under rotation. The contrast between matched and rotated histories addresses context-specific feedback. Withholding removes all report information including that marginal signal. Different histories can subsequently change both the submitted programs and their training examples. At evaluation time the intervention on delayed observations operates inside the journal history and is separate from this writing intervention.

## Client and accounting

Request the local Codex CLI with model `gpt-6.3-astra` and effort `ultra`. Use a fresh temporary directory, a fixed response schema, ephemeral mode, ignored user configuration, read-only sandbox, disabled shell and disabled multi-agent tools. The command accepts a single prompt on standard input. Reserve the case before calling. Set a 1,200 second execution deadline, a maximum of 24,000 ASCII input bytes and a validation ceiling of 8,000 response characters. These limits fix opportunities and maximum payloads. Token usage, wall time and prompt length can vary. A response-length rejection occurs after delivery.

Retain private receipts for failures as well as valid replies. Record the intended case, request digest, elapsed time, reconnect count, client version and available token counters. Treat cached input and reasoning output as subsets. Report a total as provider-reported or computed from complete input and output. An unknown quantity is never set to zero. Record whether model and effort were explicitly observed. CLI configuration alone does not independently verify either. Distinguish a missing price from a free request.

The [synthetic rehearsal](rehearse.py) constructs every opportunity on four waves of 24 simulated journals, deliberately setting every eleventh submission to invalid starting at zero. Its [receipt](rehearsal.json) records zero model calls. None of these simulated outcomes bears on the efficacy of the agent.
