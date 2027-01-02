# Developer guide

Start with the [user tutorials](wiki/Home.md) to understand the research workflows.
Implementation and deployment details are organised below:

- [Repository layout](architecture/repository-layout.md): source ownership, runtime assets and skills.
- [Model integration](architecture/model-integration.md): pretrained methods, Factory-trained models and RSI artifacts.
- [Services and operations](architecture/services.md): local/online deployment, API/MCP processes, worker pools and job recovery.
- See [Retrieval adapters](development/retrieval-adapters.md) for tool registration, database responses and offline contract checks.
- [Installation](installation.md): dependencies, optional components, model weights and health checks.

## Keep the repository front page current

Edit `README.md` and `README_CN.md` together when the supported modes, default
installation, model access or navigation changes. The two catalog tables use the
same server snapshot, Pfam statistics and source groups as the homepage. After
updating those inputs, run the following with Node 24 from the repository root.

```bash
node frontend/scripts/sync-readme.mjs --write
node frontend/scripts/sync-readme.mjs --check
```

Only the content between the two catalog comments is generated. The script
works offline and leaves examples and instructions alone. The frontend tests
also check the links to repository files, both installation examples, the
preprint entry in `docs/CITATION.md` and [screenshot hashes](images/README.md).

To check both README tables and compare their server snapshot with the public
Model Plaza, run this read-only check.
It needs network access and is separate from the offline test suite.

```bash
node frontend/scripts/sync-readme.mjs --check-live
```

It compares the server counts and each model's public name, category and
inference flag. A change in order or date alone has no effect. Tools enter
the snapshot as a count. The check does not run predictions. If the service
reports an incomplete catalog, repeat the check once the service recovers.

When the catalog changes, inspect the output of
`node frontend/scripts/catalogue-snapshot.mjs` before replacing
[`hostedCatalog.json`](../frontend/src/lib/hostedCatalog.json). Keep the
last verified snapshot until the new listing is complete. Then run
`--write` and `--check-live` with `sync-readme.mjs` and review both tables
in the diff. Pfam panels, database groups and literature sources still
come from the local homepage files.

For changes to the quick start, check the installation and launch commands
against the actual argument parsers. Keep the [English](installation.md#skip-the-third-party-skills-library)
and [Chinese](installation.zh-CN.md#跳过第三方科学技能库) instructions for skipping
the skills download in sync with the default installation. The tests parse
the examples as data without running shell commands from Markdown.

When changing online limits, update both comparison tables and the
[access guide](online-access.md). The same check covers the conversation
and prediction allowances, reset time, upload size and Researcher attachment
limit. Run it at the repository root in the platform Python environment.

```bash
PYTHONPATH=src python -m pytest -q tests/platform/test_incremental_install.py tests/platform/test_deployment_services.py -k documented_
```

For Scientist results, check the [study guide](rsi/README.md) against the
published tables. The `model-registry` job checks the five standard-library
readers directly or through their release tests. To repeat the numerical
checks locally, run these commands from the repository root.

```bash
python -B -S scripts/rsi/evaluation/audit_indexing.py
python -B -S scripts/rsi/evaluation/audit_coverage.py
python -B -S scripts/rsi/evaluation/audit_assessment.py
python -B -S scripts/rsi/evaluation/audit_alerts.py
python -B -S scripts/rsi/evaluation/audit_transfer.py
```

These checks require no private archives, model calls or provider accounts.
They verify published calculations. Follow the linked study guide for the
separate resampling and source checks.

## Maintain the tutorials

The in-app Manual and Agent use the canonical tutorials in `docs/manual/en/` and
`docs/manual/zh/`, indexed by `docs/manual/catalog.json`. Update both languages
when behavior changes, then run this from the repository root:

```bash
python scripts/sync_platform_docs.py
python scripts/sync_platform_docs.py --check
```

Wiki pages, legacy manual files and `docs/README.md` are generated views. Edit
the source tutorials or generator instead of those views.

## Maintainer checks

From the repository root, use the installed platform Python environment:

```bash
python scripts/check_repository.py
python scripts/check_layout.py
python scripts/validate_skills.py
python scripts/sync_platform_docs.py --check
PYTHONPATH=src python -m pytest -q tests/models/test_model_family_boundaries.py tests/models/test_model_identity.py tests/models/test_managed_model_runtimes.py tests/agent/test_tool_runtime.py
```

These are targeted layout, documentation and model-integration checks; they do
not replace regression tests for the areas you change. See the
[service guide](architecture/services.md) for API, MCP and worker startup, and
the [directory guide](architecture/repository-layout.md) for source and runtime ownership.
Current UI screenshots and capture details are listed in [images/README.md](images/README.md).

## Development checkpoints

Complete one coherent behavior change, then review its implementation before
starting another feature or preparing a commit. Also stop for this review when a
fix introduces a second path for the same behavior, another compatibility
exception, or a dependency across package boundaries.

1. Trace the affected user action through API, worker, MCP and model code. Keep
   each policy and state transition in one owning module; callers use its public
   interface.
2. Inspect the diff and existing implementations. Consolidate repeated validation,
   configuration and lifecycle logic. Remove a replaced path only after checking
   callers, saved jobs, CLI entry points and tests.
3. Keep compatibility at an explicit boundary. New code imports the owning package;
   modules in the same RSI engine use relative imports. Preserve standalone bundle
   execution, stable tool names and frozen research evidence. Do not relax source
   hashes or numerical verification to make historical results pass.
   Published scientific modules may bind their complete source bytes, including
   imports. Check saved feedback and a registered model before consolidating them;
   use a new policy version when those bindings would change.
4. Run the maintainer checks above and focused behavioral tests. Changes to a
   bundled runtime also need a standalone execution check; changes to research
   validation need replay and rejection checks.
5. Update the existing architecture or user documentation when behavior changes.
   Keep machine-specific profiles, experiments and verification logs in the ignored
   runtime or research directories. Commit refactoring separately from unrelated
   features.

Remove investigation-only traces and their configuration switches when closing a
fix. Operational diagnostics belong in the existing job or service logs, tied to
the actual task identity; do not keep hard-coded investigation sessions in model
or request code.

Keep experimental fixes provisional until the intended behavior passes its
acceptance check. A passing protocol or regression suite is not evidence that a
model-quality workaround helped. Retain the failed experiment and its source
binding separately instead of adding another special case to the main path.

Review the affected subsystem as a whole after every two or three feature batches: identify
cycles, duplicated state, obsolete adapters and oversized modules with unrelated
responsibilities. Refactor around those responsibilities, rather than moving files
only to make directories look smaller. Record concrete unresolved issues with an
owner and next verification step; do not create a parallel checklist for every fix.

## Consolidation priorities

Address these responsibilities when next changing their subsystem. Keep each
refactor separate from new product behavior, with a bounded regression target.

| Subsystem owner | Consolidation target | Verification before merging |
| --- | --- | --- |
| Chat UI (`ChatPage.tsx`) | Keep sidebar metadata and refresh ordering in `useChatSessionHistory.ts` / `chatSessions.ts`, response/retry lifecycle in `chatActions.ts`, and navigation in the page; separate composer responsibilities when next extending them | Switching mode or session must preserve running jobs, drafts and streamed answers; delayed cancellation and interaction acknowledgments must not affect another conversation |
| Training pipeline (`train_operations.py`) | Separate dataset preparation, training launch and result packaging; use the shared admission policy | Dataset split validation, resume checkpoints, queued cancellation, online ESM2 8M restrictions and artifact ownership |
| Model API (`custom_model_api.py`) | Keep training, evaluation and prediction submission separate; share ownership and admission policy | Owner isolation, online limits, idempotent queue submission and existing route contracts |
| RSI engine (`generated_context*.py`) | Share new execution primitives without rewriting published source-bound policy versions | Standalone bundles, saved feedback replay, registered-model inference, strict scope checks and complete source bindings |
| Model registry (`scientist_model_library.py`, `capability_catalog.py`, `shared_model_publication.py`) | `mcp_tools/models/evolved/catalog.py` owns recorded discovery caching; `capability_catalog.py` owns current/public filtering and compact Scientist program cards. Search callers rank references and load only the selected page; keep discovery separate from scientific admission and execution. Keep full acquisition verification separate from host-prepared inference; `inference_audit.py` owns runtime-specific audit indexes and signed references to immutable model packets and `inference_evidence.py` owns their dependency/content bindings | Preserve immutable evidence bindings and retirement checks; reject changed source/data, forged records and changed ancestry; compare complete evidence snapshots, actual prediction values and cold/warm latency |
| Session result access (`workspace_preview.py`, `research_workspace.py`) | Keep structured inspection and targeted reads in the shared file interface; distinguish inputs, outputs and omitted records without harness-specific prompt rules | Reloaded conversations must recover queried records and correct units through actual file reads; preserve bounded output, session isolation, pagination and immutable result receipts |
| Researcher review (`researcher/source_review.py`, `researcher/source_validation.py`) | Keep model calls, recovery and receipts in the coordinator; decode and validate all responses through the pure source-validation module. Resolve unsupported field-to-value relationships before promoting a semantic reviewer | Unchanged decisions on saved-response replay, followed by new-protein and complete multi-chapter acceptance checks |

The layout check rejects imports from shared Harness contracts, runtime discovery,
protocol adapters, Web transport and sandbox modules back into worker entry
points. The dispatcher owns worker selection; reusable events and session argument
validation belong in their owning modules.

Scientist partition validation, evaluation identities and scoring belong in
`src/agent/harness/research_evaluation.py`. Data preparation, fitting and independent
admission use that module; it must not depend on executors or workspace services.
Task episode construction belongs in `research_episodes.py`; `research_dataset.py`
coordinates table preparation, while `research_data_store.py` owns protected views
and immutable partition bindings. Resume uses the same metadata builder as preparation.

Chat response, approval and retry actions share `frontend/src/lib/chatActions.ts`.
Sidebar metadata, cache writes and refresh scheduling belong in `useChatSessionHistory.ts`;
`chatSessions.ts` owns metadata reconciliation and request ordering. Bootstrap and
periodic refresh use the same path. Browser metadata is a preview, never proof of
session ownership. A late list or deletion response must not restore a removed row
or change the selected conversation. Successful creation and deletion invalidate
the previous coalesced list read through `readRequests.ts`.
The page owns session selection and optimistic first-turn submission;
`useChatStream.ts` owns rendered stream state and `sse.ts` owns transport recovery.
Capture the original session and stream before an asynchronous action. Its late
result may update that session only; stopping one conversation must never abort
the currently visible conversation by looking up a different stream after awaiting
the server. Detaching a reader during navigation does not cancel the server job.

Frontend CSV/TSV display parsing belongs in `frontend/src/lib/delimitedTable.ts`.
Chat attachments, file previews and model-result tables share it; keep quoted cells,
identifiers and numeric precision as strings. Preview limits stop at complete
records. File changes must discard stale reads without changing original downloads.

## Temporary branches and routine updates

Use `main` for releases. Open a PR against it for short-lived development
branches such as `fix/...`, `feature/...` or `refactor/...`. The
[cleanup workflow](../.github/workflows/branch-cleanup.yml) removes merged
temporary branches after checking the PR, branch protection, current commit
and other open PRs. It leaves unmerged human work and forks alone. A closed
unmerged bot PR is eligible only for an unmodified, single bot commit. The workflow
checks the 100 most recently updated closed PRs on a regular push to `main`,
once a day and on manual runs from `main`. This also covers squash merges.
A direct push can remove a temporary branch only when its exact tip was
included in the push and the branch has no PR history.

[Dependabot](../.github/dependabot.yml) groups scheduled version updates each
Monday, with one open slot each for Python, the frontend and GitHub Actions.
Security fixes have separate allowances. Dependabot may replace superseded PRs.

[Harness release watch](../.github/workflows/harness-updates.yml) checks each
candidate on a separate read-only runner with isolated loopback inference.
A failed or skipped native check blocks that candidate. A successful scheduled
or manual check on the default branch can open a draft from a separate runner.
If GitHub rejects PR creation, review the repository's Actions permissions.
A failed proposal removes only its newly created branch if no review uses it
and its tip is unchanged. Review the draft and any outstanding live checks
before merging. Runtime activation remains a separate deployment step.

## Before a commit

Use Python 3.12 and Node 24. Keep credentials, runtime installations, session data,
training weights and research evidence outside source control. Optional scientific
skills stay in their Git submodule; do not copy the vendor checkout into Git.

Run `python scripts/check_repository.py --staged` and `git diff --cached --check`
against the proposed commit. The repository check detects private paths, large
blobs and known credential patterns (including example ZIPs); it is a guardrail,
not a complete secret scanner or security audit.

For a release, use a clean source checkout without `.env` or model credentials:

```bash
PYTHON_DOTENV_DISABLED=1 PYTHONPATH=src python -m pytest -q
cd frontend
npm ci --no-audit --no-fund
npm test
npm run build
```

Run service/worker integration tests on Linux with bubblewrap available. Real GPU
inference, public services and live model-provider probes are separate acceptance
checks, not implied by offline regression.
Native Kimi protocol checks are opt-in through `VENUS_TEST_KIMI_BIN` (2.5.2) and
`VENUS_TEST_KIMI_LEGACY_BIN` (0.19.2): run
`tests/harness/providers/test_native_kimi_web.py` with the installed platform Python. These
tests start the actual SDK and isolated MCP process with a localhost mock model;
they cover tool execution, stream recovery, authentication and cancellation
without making an external LLM request.

CI checks source boundaries, tutorial consistency and the frontend; full backend validation uses the installed platform
environment. Refresh README screenshots when navigation changes, recording their
capture details in `docs/images/manifest.json`.


## Publishing a release

Update the Python, frontend, lockfile and container-default versions together and add `docs/releases/vX.Y.Z.md`. Run `python scripts/check_release.py`. Merge the reviewed source into `main` before creating the corresponding annotated tag.

The tag workflow reruns repository/frontend checks, verifies that the tagged commit belongs to `main`, scans the source archive with the checksum-pinned Gitleaks binary, and publishes the archive with SHA-256 checksums. It uses the repository's ephemeral Actions token; no publishing credential belongs in `.env` or the source tree.

Scan Git history separately before a release. Removing a secret from the current tree does not revoke a historical credential; credential rotation and any coordinated history rewrite are separate operations. Gitleaks exceptions must be narrowly scoped to reviewed synthetic fixtures or public data identifiers, never whole test directories or historical secret commits.
