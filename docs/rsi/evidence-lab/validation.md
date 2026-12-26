# Validation record

The tests below concern the opt-in research notebook and related platform boundaries. Counts for different environments overlap. The website was exercised in development. The public deployment, online manuscript, registered production policies and repository main branch were left unchanged.

## Live checks

- The standalone CLI initially returned a model availability error. The successful path used the installed desktop runtime and its existing login. The preliminary check is excluded from the study totals because a complete usage receipt was unavailable.
- The original desktop paths completed 10 calls. The masked-history branches completed four more. A separate Linux-to-workstation SSH repeat completed all five steps, including three new proposals and a final report. The receipt log records transport retries. Requested model, client version and provider-confirmed checkpoint are separate fields. [Accounting](README.md) covers all 19 completed desktop requests.
- The first free web check stalled during dependency imports on shared storage and timed out before dispatch. Two direct guarded notebook calls then succeeded. A fresh development session subsequently exercised the real FastAPI chat router and visitor middleware with the same free model. Agent consumed one allowance and Researcher consumed the second. History and ZIP reads did not increase usage. Another Agent request returned HTTP 429 and an online Scientist request returned HTTP 403 with no provider call. All four provider receipts reported zero cost. See [redacted receipts](online-results.json). A separate dry run did not dispatch a call.
- Website validation used a loopback development server and an in-process HTTP client. Network behavior at any public reverse proxy, future model availability and the remaining balance of a real account were not measured.

## Software checks

| Environment | Scope | Outcome |
|---|---|---|
| Linux development host, CPython 3.12.16 | Notebook, SSH, real sandbox, web session and quota guards, free-provider policy, original literature records, reports, dossiers and science goals | 333 passed twice |
| Windows, Python 3.14 | Notebook, collection, archive replay, provider adapter and evidence API | 207 passed, 2 Linux-only tests skipped |
| Node 24.15.0 and npm 11.21.3 | TypeScript, frontend test suite, production build | 273 passed and build succeeded |
| Chrome on Windows | Synthetic model and session, real notebook, real FastAPI evidence router | Reload, three generations, duplicate-policy failure, interim state and downloads passed |
| Chrome on Windows | Original review and open-access reports plus new SSH report | 15 summaries and usage displays matched. All 150 manifest members matched the downloads byte for byte |

The narrow-screen Chinese and desktop English checks included simulated services. The offline archive replay denied new model requests. The website quota test with a real provider and the browser tests with deterministic data are distinct checks.

### Reproduction

Use the platform environment and a separate data root. The Linux suite requires a functioning Bubblewrap installation and the project's Python dependencies. From the checkout root run

```sh
export PYTHONPATH="$PWD:$PWD/src"
export PYTHON_DOTENV_DISABLED=1
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python -B -m pytest -q -p no:cacheprovider -p pytest_asyncio.plugin --tb=short \
 tests/rsi/test_evidence_lab.py tests/rsi/test_evidence_arms.py \
 tests/rsi/test_evidence_collection.py tests/rsi/test_evidence_external.py \
 tests/rsi/test_evidence_crosscheck.py tests/rsi/test_evidence_bridge.py \
 tests/web/test_evidence_api.py tests/rsi/test_openrouter_policy.py \
 tests/web/test_online_access.py tests/web/test_http_security.py tests/web/test_chat_session_security.py \
 tests/rsi/test_literature_fallback*.py tests/researcher/test_research_report.py \
 tests/researcher/test_research_dossier.py tests/rsi/test_web_science_goals.py
(cd frontend && npm test && npm run build)
python -B scripts/evidence_lab/browser_smoke.py --dist frontend/dist \
 --screenshots /tmp/notebook-qa --replay /path/to/report.zip
```

Repeat the last option for multiple report archives. The browser smoke test requires Playwright and a Chromium browser. The data-only [replay commands](README.md) require neither the browser nor a provider connection.

## Failure record and corrections

1. **Collection.** The initial protein structure query exhausted eligible records in the 2025 stratum. The entire first wave was collected again using the same replacement query across years. [The aborted attempt](../../../src/agent/scientist/evidence_lab/data/collection_failure.json) remains in the source tree.
2. **Model transport.** The legacy CLI probe failed. The working desktop client retried its transport before returning a completed turn. Missing costs and checkpoint identities remain unknown. The first online import timeout is saved in the provider log.
3. **Session and display.** Old archives lacked a public generation field, which enabled an invalid fourth trial in the interface. History now derives the generation from stored trials without rewriting archives. The final browser assertions require a disabled fourth test and an available report action. Quota admission now follows parent validation and acquisition of the writer lock.
4. **Portability.** The original report for open access exposed a final-bit difference in a Brier gain during Linux replay. Archived requests remain byte-verifiable. Equivalent calculated statistics are compared separately from the original prompt and prose. The independent implementation uses rational arithmetic for article predictions and losses. The two original exports contained 6,000 paired predictions in total. The maximum absolute discrepancy was 1.11 × 10⁻¹⁶. The 64 holdout rows and four discarded-policy rows matched within 5.56 × 10⁻¹⁷.
5. **Environment setup.** Windows lacked a test dependency in the first collection. The broader Windows run then reached a Linux-only scheduler import and reported 7 failures and one error. A minimal Python 3.10 check could not import the initial UTC alias. The collection helper now uses the portable timezone API. The platform test target remained Python 3.12. Early WSL checks lacked archived inputs and Biopython and used an older Bubblewrap without the required environment-clearing option. That run reported 321 passes and 8 failures. Restoring the archive and dependencies resolved the report and historical cases. The sandbox test ran on the Linux development host without relaxing its controls.
6. **Superseded Linux runs.** Two slow shared-filesystem tests were interrupted after clean, isolated runs completed. One had loaded different revisions of the quota callback during development (seven failures), lacked six historical inputs and recorded three timeout failures. The other was interrupted after 70 passes. The final Python 3.12 runs used one consistent source revision, complete fixtures and a dedicated interpreter. Previous logs were retained separately.
7. **Scientific failures.** The original open-access proposals at G1 and G3 failed the first comparison. The accepted update changed sign across the two final samples. The review-indexing G3 revision lost to G2 in both samples, including in the SSH repeat. No real provisional reversal occurred. Tests of the reversal boundary are synthetic. No claim about a generally optimal reversal decision follows from these data.
