# Reproducing the operator study

## What the checks establish

Run `python -B -S verify.py` in this directory using Python 3.12 or later. Run from a full source checkout or the corresponding study archive. The verification path uses only the standard library. It requires neither a model account nor network access. It does not launch a service. The original control analysis and the new writer experiment share the same development papers.

| Question | Offline check |
|---|---|
| Did the starting learner reproduce its measurements? | [Original fit](verify.py) and [second calculation](independent.py) |
| Which formulas were on offer? | [Schedule, environment request and input digests](operator_lock.json) and [decision replay](operator_pilot.py) |
| Did the scheduled proposals replace their parents? | [Reconstruction from the earlier eight groups](validate_operator.py) |
| What did the learned updates and gates do separately? | [Common readout](operator_readout.py) and [independent arithmetic](audit_operator_transfer.py) |
| Would a later judge pick more useful successors? | [Matched voting](successors.py) and [independent votes and costs](audit_successors.py) |
| Would the old version have helped after installation? | [Offline Scientist monitor](../../../src/agent/scientist/evidence_lab/revision_monitor.py), [sequential replay](restoration.py) and [independent check](audit_restore.py) |
| How much does each sampling unit matter? | [Paired restarts](precision.py) with independent checks of fresh target decisions |
| Were sample sizes sufficient? | [Census](test_era_census.py), [eligibility bounds](era_verify.py) and [publication language counts](language_count.py) |

[The writer verifier](verify_writers.py) reconstructs the numeric input to each request, checks its digest, replays submitted numerical trees, and recomputes replacement and subsequent transfer data. The operator protocol and numeric interpreter were committed in `638df55` before requests. The readout implementation in `7949cd4` and further diagnostics in `5f72051`, `f6ed61a` and `5d08363` were developed during collection before reviewing the programs or their scores. These are local study plans. They were not registered with an independent registry. Additional diagnostics cannot overturn a failed primary criterion.

## Limits of reconstruction

The public records provide numeric submissions, anonymized measurements and delivery accounting. They do not contain private prompts, free-text hypotheses, raw model replies, credentials, article-level identifiers or raw bibliographic responses. The independent calculations check analysis and decision logic on the same frozen measurements. They are not new biological experiments, independent annotations or additional model calls.

On the original host, `python -B -S operator_pilot.py --verify-private` checks the local request receipts. `python -B -S era_census.py --verify-private` and `python -B -S era_metadata.py --verify-private` validate the locally retained projections. `python -B -S era_capacity.py` needs the full historical inventories. It compares two implementations of eligibility accounting without opening any saved assessment labels. The public aggregate checks cannot reconstruct article or journal identities, demonstrate that the service originally returned the same content, or detect omitted requests outside the ledger.

## Interpreting actions

An entry refusal leaves the previous program in place. A withdrawal does the same after a trial. Only acceptance installs a successor. The [separate restoration check](RESTORATION.md) applies a monitor after installation. A shadow vote on a rejected proposal never restores a program. An observed restoration in this replay does not imply that a deployed system changed. Across all policies, only an earlier follow-up can change what the monitor will do next. The current follow-up can measure that choice after it is committed.

A proposed expression is a bounded numerical tree. It runs without importing source from model output. The new module provides a pure in-memory API. A calling process supplies a pair of version digests, an upper disposition and the monitoring difference to `Monitor.review`. The returned immutable choice exposes the installed and active versions. Passing the delayed follow-up difference to `finish` yields the next history. The scientific comparison uses one history per path, and fixed-offer replay preserves each recorded parent even where the shadow decision differed.
