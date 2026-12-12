# Repository layout

One source checkout runs local and online services with separate state roots.

```text
frontend/                       React UI, styles, assets and frontend tests
  src/styles/                   Shared UI rules, ordered by src/styles.css
  src/pages/chat/               Session recovery, timeline, model selection, quota and attachments
  src/pages/training/           Dataset selection, training options, job streams and metric views
backend/                        HTTP API, auth, quotas, sessions, persistent jobs
  scheduler/                    Shared job API, leases, worker pools, resource slots and recovery
  compute/                      Cluster adapters, quota admission and job lifecycle policy
  web_v2/                       HTTP routes, sessions, request validation and event delivery
mcp_tools/                      Shared scientific capability service
  mcp_server.py                 MCP HTTP entry point
  scheduler/                    Tool discovery, MCP transport and job submission adapters
  models/
    pretrained/                 Upstream prediction/design/docking methods
    factory/                    Platform training and checkpoint prediction
    evolved/                    Internal RSI evidence and offline replay
    profiles.py                 Runtime configuration (metadata, no weights)
    execution.py                Isolated environment command dispatch
  tools/                        Search, databases, files, sandbox, calculations
  common/                       Shared input/output and scientific helpers
src/agent/                      Agent, Scientist, Researcher orchestration
  graph/                        Conversation and research graph nodes
    pi_retrieval.py             PI literature, web and database retrieval for reports
  harness/                      Live harness adapters, audit entry points and session isolation
  harness_archive/              Immutable replay verifiers for historical runs
  scientist/prompts/            Versioned planning, execution and review instructions
  rsi/                          Research lifecycle, evaluation and admission
    engine/                     Reusable execution and evaluation primitives
    artifacts/                  Model/method contract and selected releases
    datasets/, cases/            Data adapters and paper-specific reproductions
    campaigns/                  Multi-topic study orchestration
  skills/                       Native SKILL.md packages
    vendor/scientific-agent-skills/  Intact optional upstream Git submodule
configs/                        Runtime, queue, install and research configuration
requirements/optional/          Opt-in Cube/E2B dependencies
requirements/macos.txt         macOS dependency profile
scripts/                        Service launch, installation, migration and examples
tests/                          Python tests grouped by the component they exercise
  agent/, harness/, scientist/  Chat orchestration, harness protocols, Scientist service
  researcher/, rsi/             Report generation and RSI research engine
  jobs/, web/                   Queues, PBS/Slurm, HTTP endpoints and online policies
  mcp/, models/, platform/      Tool gateway, model behavior, installation and configuration
  support/, integration/        Shared fixtures and live checks
  harness/providers/            Provider adapters, protocols and native transport
  rsi/cases/, rsi/datasets/     Paper reproduction cases and dataset-specific protocols
frontend/tests/                 UI component and interaction tests
docs/manual/                    Canonical bilingual platform manual
docs/wiki/                      Generated manual pages and installation guides
docs/images/                    Current UI screenshots with capture provenance
archive/                        Optional local history (ignored; absent from releases)
runtime/local/                  Local sessions, queue, artifacts, installed models
runtime/online/                 Online sessions, queue, artifacts and policy state
research_runs/                  Research evidence and immutable historical runs
ckpt/                          Existing factory model weights (compatibility store)
data/, example/                 Shared datasets and examples
```

## Ownership rules

The frontend renders state and calls the API. The API authenticates owners, validates
inputs and enqueues work. Independent workers claim leased jobs and persist events.
Scientific capabilities are served through MCP; model packages own implementation
and runtime adapters. Agent code plans work and calls tools; it does not contain
another copy of model inference code.

The API, Agent and MCP import `backend.scheduler` for job submission, slot
acquisition, cancellation and status. `mcp_tools/scheduler/` translates MCP
requests into operations on that queue. It has no independent pool. The shared
scheduler imports without FastAPI. At execution time, application policy in
`backend/compute/` checks quotas, tool access and research checkpoints.
Keep HTTP handlers out of queue storage and worker ownership checks. Old Web
module names are aliases to the same objects for deployments in transition.

The chat route owns the active session, draft and stream lifecycle. Its modules in
`frontend/src/pages/chat/` project snapshots into checkpoints and history rows
and render chat-specific attachment controls. Shared session, SSE and API code
lives in `frontend/src/lib/`. Researcher and Scientist keep their own panels.

The training page composes setup, preview, settings and monitoring.
`useTrainingForm` owns input selection and preview state. `useTrainingJob`
owns execution and updates. In the API, dataset checks and argument preparation
live in `custom_model_inputs.py` and `custom_model_arguments.py`. Advanced
routes share result conversion in `advanced_tool_results.py` and parse design
options in `sequence_design_options.py`.

Historical runs use the [pinned verifier archive](../../src/agent/harness_archive/README.md).
The active registry does not enumerate this directory. Keep the snapshots
unchanged when updating live adapters.

Harness runtime discovery belongs to `agent.harness.installation`. Agent and
Scientist services and standalone goal runners call this module directly. The
installation root locates binaries and receipts; discovery must not load Python
source from that root or construct a Web service. The module keeps
the existing environment > managed receipt > legacy installation/PATH precedence.
The research CLI retains a thin compatibility entry point. Frozen experiments
keep their original source snapshots and bindings; changing current discovery
does not migrate an earlier experiment.

Kimi protocol selection belongs to `agent.harness.kimi_adapter`, with the existing
`adapters.KimiAdapter` import retained for compatibility. The adapter probes the
configured executable before selecting the supported 0.19.2 server or 2.5.2 Web
protocol. The Web transport, transcript projection and ephemeral sandbox each
have one module; they share the existing MCP worker and audited filesystem mounts.
The Web server requires its private bearer token, and task instructions are bound
to its private `SYSTEM.md`. Reconnection replays transcript cursors without
resubmitting a prompt or duplicating tool events. Cancellation waits for the server
and MCP worker to stop, then removes temporary credentials.

Provider response receipts remain the source for reported token accounting. The
native session rollup is recorded separately: it can still be zero immediately
after turn completion and must not erase a nonzero streamed observation. Neither
runtime usage nor a connection check independently verifies provider billing.
The legacy RSI runtime and its published source bindings are not rewritten by a
protocol upgrade.

Prediction result plots belong to `mcp_tools/common/visualization.py`; API
workflows import those functions instead of maintaining their own renderers.
Legacy Quick and Advanced routes use canonical package imports. Compatibility
belongs at the route boundary, not in repeated import fallbacks.

Chat streaming separates transport from display state. `frontend/src/lib/sse.ts`
owns event IDs and reconnects; `chatStreamState.ts` owns snapshot reconciliation
and message transitions. `useChatStream.ts` manages that state and the disposable
frame queue; `ChatPage.tsx` owns navigation and user actions. A new session, run or
user turn cannot inherit the previous streamed answer. Waiting and terminal
snapshots are authoritative, and leaving the view discards queued animation work
without cancelling the backend job.
Sidebar history uses `useChatSessionHistory.ts` for cache and request lifecycle and
`chatSessions.ts` for metadata reconciliation. The API and page share that metadata
contract. Server ownership remains authoritative; transient submission rows stay
out of persisted history, and stale refreshes cannot overwrite later user actions.

Training configuration is deterministic: the calling agent supplies explicit
settings to the shared Factory core. Code execution uses the session-bound sandbox
tools. The retired `agent_generated_code` name returns a migration response and
never starts another model request or interpreter. Training modules do not load
LLM credentials or carry a second code-generation implementation; startup owns
environment configuration.

Custom Model headers and previews use the same authorized table reader in
`backend/web_v2/custom_model_api.py`. Folder discovery applies its depth limit
before entering subdirectories and prunes inaccessible or linked directories.
Listing model folders must not require walking another visitor's result tree.

Model training streams reconstruct curves and test metrics with
`backend/web_v2/training_progress.py`, a log parser without filesystem or queue
dependencies. The model API owns job access, output files and download URLs.
Reconnecting replays the saved worker log; parsing a metric never starts a task
or grants artifact access. Model routes share JSON event encoding in
`backend/web_v2/sse_events.py`; non-finite metrics become null values for browser parsing.

Scientist keeps each iteration's submitted artifacts and review decision in its own
episode. For analysis tasks, `research_workspace.py` saves the checkpoint and
`research_analysis_history.py` resolves earlier evidence. A report can carry
forward when a completed step records its hash alongside the same computation,
the workspace bytes still match, and the new submission includes no replacement
report. SC assesses each claimed step independently. The checkpoint lists the
measurements under review, while the provenance history identifies upstream inputs.

The Researcher evidence and paragraph-revision modules live in
`backend/web_v2/researcher/`. Its HTTP and persistent job entry points remain in
`backend/web_v2`. Use `python -m pytest tests/researcher` for the report suite.
Use `python -m pytest --collect-only -q tests` to check discovery across all Python
suites without contacting a scientific service.

Researcher keeps job ownership and recovery in `backend/web_v2/research_jobs.py`.
The long-form coordinator schedules retrieval and specialist writers; document
acceptance and rendering belong to `research_documents.py`. API views and ZIP
exports use that document layer, which does not call models or launch jobs.
Completed-chapter counts and delivery status are derived from current review
receipts for both views. Specialist reports require independent source review even
when an older checkpoint has no review flag; a missing receipt or chapter identity
leaves the draft unaccepted. Writers, repairs and recovery share the document
layer's structural checks before source review. Rechecking a report preserves its
saved drafts, evidence, request budget and queue lifecycle; it never rewrites the
historical checkpoint.
Source-review receipts, revision feedback and bounded recovery belong to
`researcher/source_review.py`; author and editor modules consume those receipts
without owning the reviewer. Response decoding, complete and partial assessment
validation belong to `researcher/source_validation.py`. That pure module checks
coverage, original-source anchors and measured values without calling models or
changing report state; normal responses and retry results use the same validator.
Explicit measurement checks belong to `researcher/measurements.py`; values retain
their dimensions and unit conversions. Changes to acceptance policy invalidate
older receipts while preserving their original review evidence.
`researcher/source_repair.py` sends the author one flagged paragraph at a time.
`researcher/chapter_edits.py` maps that paragraph to its Markdown span and applies
the replacement. Document checks and independent source review then evaluate the
revised text. Unchanged neighboring paragraphs retain their review identities.
Chapter evidence selection and writer context belong to `research_chapter_context.py`.
Specialists receive topic-selected source excerpts under one serialized context
budget, with citation identities, query scope and material extraction limits.
Passage selection for both writing and review belongs to
`researcher/evidence_passages.py`. Its shared tokenizer retains scientific
abbreviations and splits structured field names for retrieval. JSON field paths
also participate in retrieval when a record is split into scalar values. Writer
excerpts retain those paths under the same total context budget; review quotes and
locations still resolve against the original record. Original records
and full prediction arrays remain in the dossier; the independent reviewer
resolves its anchors against those originals.


Scientist Web jobs retain the browser session ID in queue metadata and use its
SHA-256 digest for the session directory. MCP submission validates that mapping
before binding the child worker to the goal's workspace. The original session
identity remains unchanged for ownership checks and event recovery.

Scientist keeps each topic's source, report and evidence in its own workspace.
The case archive and its HTTP endpoints belong to `backend/web_v2/rsi_plaza.py`
and `backend/web_v2/rsi_plaza_api.py`. Owners can browse their private cases.
The operator selects cases for public preview and ZIP download. Agent and
Researcher discover callable platform tools through MCP. The gateway enforces
the archive boundary in `mcp_tools/models/evolved/policy.py`.

Tool discovery separates session navigation from model metadata. Harness adapters
use the shared discovery broker to track which tool was inspected during a turn.
The MCP discovery package owns catalog lookup and the mapping of model, dataset
and task choices to a selected tool's declared input fields. Search returns names
and summaries; only description loads that interface. Availability is refreshed
at description and enforced again by the invocation path.
Session-bound argument preparation and exposed input schemas belong to
`src/agent/harness/session_boundary.py`. Workers call that boundary instead of
importing one another. `events.py` owns the JSON event transport shared by the
worker entry point and its adapters; tool results and diagnostics retain separate
streams.

The selected tool's own input model is validated through
`mcp_tools/common/tool_arguments.py` after session paths are bound and again at
MCP admission. Native harnesses share this boundary. The common contract module
also owns closed-surface field checks and bounded feedback, including declared
fields of a malformed nested object. The session boundary owns path binding and
server-assigned workspace policy. Feedback never copies submitted values,
undeclared field names or validator traces; no compute job is created for invalid
arguments.

Model code has three owners. Upstream methods such as ProteinMPNN and LigandMPNN
use `mcp_tools/models/pretrained/`. Factory-trained predictors such as DeepSol ·
ESM2-650M use `mcp_tools/models/factory/`. Both can serve enabled tools through
the scheduler. Internal code for inspecting and replaying recorded RSI model
artifacts lives in `mcp_tools/models/evolved/`. User-facing Scientist results
are presented in [RSI Plaza](../manual/en/rsi-plaza.md).

Skills are instructions, not executable plugins. Keep upstream licenses and the
submodule revision. Native IDs take precedence; collisions use `sas_<name>`.
The generated `.kimi-code/skills/` directory is only a projection, not a source tree.

## Frontend maintenance

The browser entry is `main.tsx` in `frontend/src/`. Register pages in the route tree,
including lazy imports. Keep retired URLs as redirects when a bookmark still
needs to work. Remove the retired component and its dedicated styles together.

Use `styles.css` as the ordered import list for shared styles. Keep route-specific
rules beside the owning feature. Training, evaluation and prediction share
the presentation components in `components/ModelLabPanels.tsx`. Each page owns
its form state, submission and cancellation logic.

Run `npm test` from `frontend/` to check types, unused symbols, module reachability
and user interactions. Run `npm run build` to verify the production bundle.

## Configuration and data

`.env` stores deployment credentials and environment overrides; the gitignored
`model-config.yaml` remains the compatible LLM endpoint configuration. Runtime
installations use `configs/model_runtimes.json`; copy the disabled example only on
a new installation. Administrator availability and quotas are persisted per mode.
Dated work logs and machine-specific profiles are archived locally under ignored
`archive/research-notes/`. Experiment evidence is preserved under `research_runs/`.
Only reusable protocols and credential-free templates belong in source control.

A Scientist topic retains its program, metrics and review evidence with the
original run. See [Scientist delivery](../scientist-model-development.md) and
[RSI source ownership](../../src/agent/rsi/README.md) for the artifact lifecycle.

Do not merge local and online state. Do not move a Python venv after installation:
its entry-point shebangs can contain absolute paths. Installations can be shared
read-only; task directories, ownership databases and secret keys cannot.

Optional Cube and E2B adapters are not the active bubblewrap provider. Install their
dependency profiles only when an administrator has configured the corresponding
local service. Gradio and FRP remain in the local ignored archive and Git history, outside release sources and active imports.

Run `python scripts/check_layout.py` and `python scripts/validate_skills.py` after
changing package ownership. Preserve public tool names and model IDs. Update CLI
recipes, runtime script paths, tests and the manual alongside any moved package.

## Initialization

Use `python3 initialize.py plan`, `python3 initialize.py install` or `python3 initialize.py doctor` from the repository root.
The declarative catalogue is `configs/bootstrap.json`; implementation lives in
`scripts/bootstrap/`. See [installation and health checks](../installation.md).

## Scientist role inputs

Each episode starts with a short research objective and fresh role contexts. The
host selects the relevant instructions from `src/agent/scientist/prompts/`.
The task type inferred before planning is only a hint. A validated plan controls
the execution path and its evidence requirements.

| Role | Input | Expected output |
| --- | --- | --- |
| PI | Goal, resources, evidence and unresolved review requests | One testable direction |
| CB | PI direction, constraints and previous milestones | A plan with stable IDs, acceptance criteria and verification |
| MLS | Plan, available resources, focused tool interfaces and measured failures | Executed work, artifacts and a checkpoint |
| SC | User requirements, plan contract and independent evidence | A supported verdict or explicit revisions |

Only MLS executes scientific tools. It sees up to three detailed interfaces for
the current step. It can discover other enabled tools by category, inspect one
interface and then invoke it. The prompt cannot expand permissions. Technical
Review checks a proposed private delivery separately from SC.

The structured output contract lives in `harness/scientist_role_output.py`.
When a provider rejects that output channel, the bounded retry includes the same
schema in the instruction. Host validation still applies. Keep search guidance
and verification rules in one channel per request.

For reproducible comparisons, bump `prompts.VERSION` when the instruction
contract changes. Each private role snapshot can include the version, SHA-256
and UTF-8 byte count of its rendered instructions. The native MLS snapshot
includes the final security and discovery guidance. Byte counts describe the
instruction text only. Provider token usage comes from the API response.
