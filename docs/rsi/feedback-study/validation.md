# Validation and limitations

The study code and all data tables were tested in an isolated Linux checkout and a Windows development tree. The production deployment, default decision rule and manuscript were unchanged.

## Software

| Check | Scope | Result |
|---|---|---|
| Windows, Python 3.14.3 | Notebook orchestration, access controls, receipt verification, data collection, replay, decision logic and study analyses | 277 passed, 2 Linux-only tests skipped |
| Linux, Python 3.12.16 | Windows scope plus queue permissions, standard I/O exchange, free model restrictions, web security, reporting and fallback tests | 403 passed |
| Frontend, Node 24.15.0 | Frontend unit tests and production build | 274 passed, TypeScript and Vite build succeeded |
| Chrome and local HTTP API | Scripted model responses with both decision rules, refresh during a run, deliberate failure and report downloads | Both flows passed |
| Chrome archive replay | Three existing notebooks with original responses, including the second review-indexing run | 15 summaries and all 150 archive members matched |

The Python suites overlap. Their totals should not be added. The two skipped Windows tests require POSIX queue permissions and a Linux standard I/O server. The Windows test client raised a Starlette deprecation warning. Neither the new live study nor its control used the scripted model responses from browser tests. No new online provider test was charged to either research arm.

### Reproduction

From the repository root, follow the [read-only commands](README.md). The interpreter needs only the Python standard library for these replays. The website tests also need the project runtime and a browser.

```sh
python -B -m pytest -q -p no:cacheprovider \
  tests/rsi/test_evidence_lab.py tests/rsi/test_evidence_collection.py \
  tests/rsi/test_evidence_bridge.py tests/rsi/test_evidence_external.py \
  tests/rsi/test_evidence_crosscheck.py tests/rsi/test_evidence_arms.py \
  tests/rsi/test_literature_fallback*.py \
  tests/rsi/test_openrouter_policy.py tests/rsi/test_web_science_goals.py \
  tests/web/test_evidence_api.py tests/web/test_online_access.py \
  tests/web/test_http_security.py tests/web/test_chat_session_security.py \
  tests/researcher/test_research_report.py tests/researcher/test_research_dossier.py \
  tests/rsi/test_adaptive_notebook.py tests/rsi/test_collect_feedback.py \
  tests/rsi/test_decompose_g3.py tests/rsi/test_feedback_governance.py \
  tests/rsi/test_feedback_analysis.py tests/rsi/test_independent_feedback.py \
  tests/rsi/test_notebook_diagnostic.py tests/rsi/test_collect_reserve.py \
  tests/rsi/test_feedback_followup.py tests/rsi/test_proposal_shift.py tests/rsi/test_reserve_replay.py
cd frontend
npm test
npm run build
```

## Independent calculations

The [independent verifier](../../../scripts/evidence_lab/independent_feedback.py) checks the requested model, prompts, receipts and token arithmetic. It reconstructs both decision paths from the recorded responses and refits the candidates with rational arithmetic. All actions, reasons and seven numeric fields agreed for each of the 84 slots. The largest absolute difference across prompt inputs and checked fields was below 6 × 10⁻¹⁷. [The reserve test](../../../tests/rsi/test_reserve_replay.py) reconstructs each active parent from past acceptances, then independently recomputes article-level contrasts and journal-clustered standard errors at every pooled checkpoint on the 300 additional articles. The tolerance is 10⁻¹².

These checks demonstrate reproducibility from the recorded proposals. They cannot establish that a new model call would return the same proposal. Both experiments requested the same desktop profile through Codex CLI 0.180.0-alpha.5.1. An independent provider attestation of the model version, a cost and an identical realized token count per arm are unavailable. The records permit comparison at equal request and search budgets.

## Failures and amendments

- [The first collection](collection-failure-2026-12-26T061739+0000.json) stopped when a 2025 quota could not be filled after exclusions. The [coverage log](collection-coverage-initial.json) includes two timeouts during screening. Its counts were transcribed from the console. The [protocol](PROTOCOL.md) records the four sampling changes before outcome analysis. The additional sample used the same final queries.
- Both studies retained a failed masked G4 call, one in [A, supplementary material](calls/A-supplement-1-4-masked.json) and one in [B, references](original/calls/B-references-1-4-masked.json). They repeated earlier procedures and incurred 15,198 and 15,241 tokens. Neither was replaced. The CLI reported four reconnection notices and an HTTPS retry in each completed request. These transport notices did not cause additional proposal draws.
- [Primary decisions](decisions.csv) and [follow-up decisions](original/decisions.csv) retain every rejection and rollback. These decisions are separate from failed model slots. The two experiments have separate locks. The follow-up used the same development records after the primary results were known.
- An early development test ran before the primary sample existed and failed on the missing CSV. An initial read-only diagnosis command lacked a path import. Both were corrected and rerun. Neither changed a model response or a data table.

The experimental decision rule is available for private evaluation. Its failure to retain any of the 55 valid primary proposals prevents an assessment of how repeated acceptance changes the model's behaviour in that study. The follow-up permits such transitions but cannot isolate the effect of the rule from the other differences between the experiments.
