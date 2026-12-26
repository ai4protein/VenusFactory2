# Research notebook

Use the notebook to trace a question from an initial observation through three revisions of a search procedure and a downloadable report. The controls are available in an existing authenticated chat when the feature is enabled. Both English and Chinese interfaces are supported.

**Start with the [study](study.md)** for the scientific interpretation. The frozen [follow-up list](leads.json) retains review indexing as an exploratory lead and archives open access. Both remain replayable. No procedure or generated text is promoted to production.

## Using the website

1. Start a private development instance. Enable one route in the server process. Keep the production instance unchanged.
2. Open a conversation and choose **Research notebook / 研究记录**. Choose Review indexing or Open access. The notebook uses a fixed sample of public bibliographic metadata. It does not send chat messages or attachments to the model.
3. Choose **Agent** for an observation, question and caveat. In private mode choose **Scientist** to test a revision. Continue from a completed record or branch from an earlier one. The selected lineage determines the active policy.
4. Choose **Researcher** for an interim summary or, after three rounds, a report with the common held-out comparison. Online reports after Agent are descriptive. The browser displays the requested model, status, generation, decision, usage when known and run history.
5. Download the ZIP for a record. Start with `README.md`. Each complete record contains its protocol, metadata description, source links, model request, structured response, scores, paired predictions and usage. The manifest covers the selected record and its ancestors. A failed branch remains separately downloadable. Refresh the history after an interruption before deciding whether to retry.

### Private desktop

Set `WEBUI_V2_MODE=local` and `VENUS_EVIDENCE_DESKTOP=1`. Use a direct loopback connection with the chat session token. Proxied requests and cross-origin writes are rejected. The host must have the signed-in desktop runtime identified by `CODEX_APP_RUNTIME_CLI_PATH`, or use the [SSH worker](bridge.md) when the server runs on a different machine. The workstation initiates the connection. The server never needs the desktop login. Keep a single private queue for this instance and preserve the local worker receipts for continuation.

The desktop profile requests `gpt-6.3-astra` with effort `ultra` through Codex. The experiment runs with an ephemeral read-only context, disabled shell and subagent tools, and a structured output schema. Generated programs are validated dictionaries. No returned source code is executed. A provider or formatting error ends the attempt. The previous policy survives. Transport reconnection does not authorize a change of provider.

### Online free access

On an isolated online instance set `WEBUI_V2_MODE=online` and `VENUS_EVIDENCE_FREE_MODEL=or-nvidia-nemotron-3-5-lightning-free` for the tested catalog binding. Use the normal credential store and free execution catalog. Availability depends on the service. The online notebook accepts eligible free chat bindings and exposes Agent and Researcher only. Each admitted generation consumes one website allowance, including a failed provider call. The visitor's quota is shared with ordinary chat. Invalid parents, busy writers, history and downloads do not consume another allowance. A missing or disabled binding hides the notebook. There is no fallback to the desktop or a paid model.

Both opt-in flags are absent by default. Remove the corresponding setting and restart the development instance to disable the notebook. Records are kept under `evidence-notebooks` beside the configured session database, scoped to route, owner and chat. The generic file endpoint cannot retrieve these records. Treat archives and receipts as private unless deliberately preparing a release.

## Offline verification

Use Python 3.12 or later from the repository root. These checks use the standard library and make no model calls.

```sh
python -B scripts/evidence_lab/verify_series.py
python -B scripts/evidence_lab/crosscheck.py
python -B scripts/evidence_lab/history_control.py
python -B scripts/evidence_lab/triage.py
python -B scripts/evidence_lab/archive_history.py
```

The first command replays both primary paths and the SSH repeat. It checks exact prompt digests. The original prompts are preserved in [prompts.json](prompts.json). For a platform-dependent rounding difference, the verifier checks the archived bytes against the receipt, matches instructions and supplied policies exactly and compares recalculated loss summaries with absolute tolerance below 10⁻¹⁵. The live SSH worker still requires an exact prompt match. Numerical evaluation now squares residuals by multiplication to avoid a platform-dependent power function. The original archives have not been rewritten.

The independent implementation uses rational arithmetic for probabilities and losses. With the original exported bundles, run `python -B scripts/evidence_lab/crosscheck.py --trials /path/to/trials` for additional per-article checks. The trials folder should contain one ZIP under each of `open_access/` and `review_indexing/`. All raw data needed for the tabular results are included in this checkout.

- [Initial sample](../../../src/agent/scientist/evidence_lab/data/records.csv), [sampling log](../../../src/agent/scientist/evidence_lab/data/provenance.json) and [aborted collection](../../../src/agent/scientist/evidence_lab/data/collection_failure.json). The field identifier `protein_structure` represents the final query phrase `structural biology` in every year.
- [External sample](external/records.csv), [provenance](external/provenance.json) and [analysis plan](EXTERNAL_PLAN.md). The dated labels are snapshots. Live re-queries can differ.
- [Review indexing](review_indexing.json), [open access](open_access.json), [SSH repeat](ssh_repeat.json) and [history comparison](no_trial_history/comparison.csv). The repeat is a separate run on the same data.
- [Previous campaigns](legacy-inventory.md) and [checksums](legacy-inventory.json). This is a logical archive. The source files are retained. These records do not enter the new procedure as evidence of success.
- [Validation notes](validation.md) and [online receipts](online-results.json).

## Running a new private series

With the desktop runtime configured in PowerShell, start a new output directory. Each complete path makes five model calls. Reserve enough quota before starting.

```powershell
$env:PYTHONPATH = "$PWD/src"
$env:WEBUI_V2_MODE = "local"
python -B -m agent.scientist.evidence_lab review_indexing --out ./private-trials
python -B -m agent.scientist.evidence_lab open_access --out ./private-trials
```

Use `--step agent`, `--step scientist` or `--step researcher` to limit an invocation to one step. For continuation supply `--resume` with a completed parent id and use the same topic and output path. A second trial on an already viewed sample is a repeat. Use new samples before making any claim of generalization. The fixed snapshot is a research example, with no arbitrary project execution, model-weight updates, automatic deployment or continuous background billing.

## Accounting

| Desktop series | Calls | Reported tokens |
|---|---:|---:|
| Review indexing | 5 | 76,559 |
| Open access | 5 | 76,350 |
| Additional history-control calls | 4 | 60,960 |
| SSH repeat | 5 | 76,358 |
| Total | 19 | 290,227 |

The 19 calls consisted of three Agent, thirteen Scientist and three Researcher calls. The client reported 279,766 input and 10,461 output tokens. Reasoning tokens are already included. The two matched post-fork comparisons consumed 62,243 tokens with history and 60,960 without. The original paths and SSH repeat are not additional controls for the ablation. Each desktop receipt recorded four reconnect notifications followed by HTTPS recovery. The requested model is known. The provider checkpoint and cost are unavailable. The direct desktop trials used `codex-cli 0.180.0-alpha.5.1`. Version reporting is not forwarded by the SSH worker.

The separate online checks used 2,444 tokens in four successful calls. The provider attested zero cost on each. The isolated two-unit website quota was set for verification and does not specify the remaining allowance of any user. These figures exclude the development conversation, preliminary connectivity checks without complete receipts and previous campaigns.
