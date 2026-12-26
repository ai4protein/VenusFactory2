# Verification record

## Independent replay

All 84 development requests and all 12 independent requests were checked against separate dispatch and receipt digests. The evaluator reconstructs each prompt from the allowed history before accepting a stored response. The [primary verifier](../../../scripts/evidence_lab/check_decisions.py) reconstructs the gate, audit and feedback cohorts, the selected partitions, subsequent actions and rule parameters. The [transfer verifier](../../../scripts/evidence_lab/check_transfer.py) derives the checkpoints again from the primary requests and evaluates each independent proposal against each rule. Neither verifier calls a model. The independent implementation uses rational arithmetic for the fitted probabilities and paired losses.

All three replays matched every decision label. The maximum absolute discrepancy was 1.74 × 10⁻¹⁴ or less for the primary comparison, 7.64 × 10⁻¹⁷ or less for transfer and 1.18 × 10⁻¹⁶ or less for the supplement. The tolerance was 10⁻¹². The [supplementary check](../../../scripts/evidence_lab/check_challenge.py) verified all 720 directed evaluations and the pooled results at five checkpoints. The transfer calculation checked 180 decisions and 55 aggregate rows. Those decisions comprise 12 proposals under three learner trajectories and five rule versions. Neither the repetitions nor the two labels per article add independent articles.

## Software checks

| System | Scope | Result |
|---|---|---|
| Windows, Python 3.14 | Decision updates, data boundaries, private notebook, access, recovery, original studies and complete receipt replay | 326 passed, 2 POSIX checks skipped, then 11 additional tests passed |
| Linux, Python 3.12 | Above, plus POSIX queue permissions, standard I/O service, web sessions, free model restrictions, reporting and fallbacks | 452 passed, then 11 additional tests passed |
| Node 24.15.0 | Frontend tests and production TypeScript and Vite build | 275 passed, build succeeded |
| Chrome and local HTTP API | Original, uncertainty and learning rules, each with three rounds, refresh, deliberate failure and downloads | All three flows passed |
| Historical Chrome replay | Existing open-access and review-indexing archives | 15 summaries and all 150 ZIP members matched |

The Windows and Linux suites overlap. The supplementary tests exercised the new independent sample and both-direction comparison. Primary code and primary tables were unchanged between the two runs. A Windows test client reported a Starlette deprecation warning. The two POSIX checks cannot run on Windows. Tests use synthetic responses and recorded receipts. The [request ledger](usage.csv) and [supplement](challenge/usage.csv) cover only actual model calls. Frontend smoke tests do not measure the effects of real model proposals.

## Failures and scope

The 90 primary sampling groups and 30 independent groups each met their quota. Neither collection logged a retrieval failure. Rejected and reversed updates, incorrect decisions, ties and invalid slots have distinct labels. All 108 research calls returned valid proposals with usage counts, including [12 supplementary calls](challenge/usage.csv) on 30 further sampling groups. Those groups were complete with no recorded collection failures. The browser tests deliberately injected a repeated policy. Synthetic runner tests include unmetered timeouts, rejection of malformed answers and a repeated proposal. The desktop CLI reported transport recovery separately from model attempts. No replacement draw was authorized for a failed proposal.

The [protocol](PROTOCOL.md) was written after the earlier study and before the new model calls. It is an internal plan with file digests, without prospective registration or provider attestation. The [omission analysis](omissions.csv) was added after interim decisions were visible. Article-level identity checks cannot exclude shared authors, journals or topics. The publication flags and citation counts describe the retrieval date. No assessment here establishes biological efficacy or improvement of the underlying language model.

Use the [replay commands](README.md) for offline verification. In a full checkout with project dependencies installed, the following commands exercise the new tests.

```sh
python -B -m pytest -q tests/rsi/test_decision_credit.py tests/rsi/test_collect_decisions.py \
  tests/rsi/test_collect_decision_transfer.py tests/rsi/test_learning_notebook.py \
  tests/rsi/test_score_decisions.py tests/rsi/test_decision_omissions.py \
  tests/rsi/test_check_decisions.py tests/rsi/test_check_transfer.py \
  tests/rsi/test_check_challenge.py tests/rsi/test_collect_decision_challenge.py tests/rsi/test_decision_challenge.py
python -B -S -m scripts.evidence_lab.decision_changes
cd frontend
npm test
npm run build
```
