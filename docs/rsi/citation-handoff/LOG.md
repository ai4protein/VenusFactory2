# Writer accounting in the transfer experiment

The first 96 calls use the original [numerical instructions](../citation-feedback/instructions.txt).
The [last 24](fifth.txt) refer to the extra teaching wave and fifth audit.
The original cohort is [closed](../citation-feedback/STOP.md). The only
link to its writing process is the original method, verification of its
stop and checksums. No earlier submission appears in any new prompt.

## Before a call

The method digest binds the previous stop, teaching inputs, screened
article schedule, decision plans and new authoring code. It requires the
[prior development conditions](../citation-feedback/CAPACITY.md). The
[delivery module](transfer_log.py) uses the original pinned CLI invocation,
usage extraction, expression validator, cross-check of totals and batch
locking. The [new resource plan](TRANSFER.md) supersedes the deadline and tail
probability in the earlier fifth-offer plan. It fixes 1,200 seconds per
invocation. Reserve the three jobs in order before any one starts. A
reservation consumes its slot. Record each terminal status in the same
order regardless of process completion time.

A block is a set of three distinct histories. It is the pairing unit for
model requests. Separate calls do not imply independent model seeds.
Request and receipt digests distinguish prompts from terminal records.
Two writers can receive identical prompts, especially in the first
generation. A writer sees its own offers including nulls and the reports
for its information condition. Digest equality at the prompt level does
not identify the author.

## Recovery and publication

The first four waves use 32 batches. The fifth uses eight batches
under a separate header. A recorded start without a matching sealed
batch prevents a restart. A fully committed prefix can be traversed
again from its beginning. The program checks the reconstructed prompts,
private receipts, projections and chain before issuing any remaining
requests. The final chain digest is derived from the projections before the private
chain is closed. It must match the recorder's independently computed value.
A completed chain cannot be reopened for dispatch. A terminal
record with missing usage has an explicit missing value and prevents
scientific release. A failure to confirm the requested model is distinct
from an explicit mismatch, which stops dispatch.

From this directory, run the commands below in order, committing each
lock and verifying its identity before advancing. The author command
requires a configured local CLI. The public check uses no service.

1. Run `python -B -E -S transfer_author.py --freeze` after the article
   schedule has been committed. Commit the method lock.
2. Run `python -B -E -S transfer_author.py --author DIGEST` with the
   exact printed method digest. Keep all original receipts private.
3. Run `python -B -E -S transfer_author.py --private` to verify the
   projections against the original receipts.
4. Run `python -B -E -S transfer_author.py --export` once.
   After an interrupted export, this offline step can restore only
   missing files. Every existing byte must match the private replay.
   Validate the archive with `python -B -E -S transfer_author.py --check`.
   Commit the six typed projections and archive lock. An ineligible
   archive documents a stop. A zero exit code for replay only verifies
   the archived accounting.

The public archive permits reconstruction of all request hashes, numerical
reports, previous drafts, predictions, failure status, recorded resource
counters and batch digests. It excludes raw answers, text examples,
identifiers and usage events. A reviewer can recompute the complete
and measured-only totals. Checking that the CLI supplied those counters
requires the private receipts. The deployment and its defaults play no
role in this study.
