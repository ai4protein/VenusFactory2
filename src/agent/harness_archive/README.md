# Historical Harness verifiers

These snapshots replay earlier Scientist runs. They are excluded from the active
adapter directory and never registered as execution providers. Keep this folder
next to `harness/` in any deployment that audits historical results.

| Archive | Evidence it can replay |
| --- | --- |
| `_legacy_native_v2` | Original native team protocol |
| `_legacy_v4_{contracts,events}.py` | Profiles and traces recorded before role isolation |
| `_legacy_pre_critic_repair` | Critic decisions before the repair step |
| `_legacy_pre_phase_contract` | Earlier phase handoffs |
| `_legacy_pre_claude` | Team runs before Claude support |
| `_legacy_pre_tool_policy` | Runs before the current tool policy |

Use the normal audit entry point. It selects a verifier by the recorded source
hashes, checks the exact files and verifies their digests. The package keeps
historical import paths valid without importing the snapshots at startup.
Never load executable verifier code from a submitted run directory.

Preserve bytes, line endings and the per-capsule Git attributes. Add a new
version and pin its hashes when the protocol changes. To verify the archive,
run `python -m pytest -q tests/harness/test_harness_archive.py tests/harness/test_native_expert_audit.py`.
