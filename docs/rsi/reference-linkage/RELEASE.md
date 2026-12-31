# Reproducing the transfer analysis

Use a trusted revision and preserve the repository layout. The analytical replay consumes the numerical release and selected files from the original writing experiment. No article download, language-model service, secret, GPU or network access is needed. The tested interpreter is CPython 3.14.3 with NumPy 2.5.5. Set the numerical library thread count to one for small batches.

The [source verification](../adaptive-audit/README.md) checks how every offer was obtained. The transfer replay uses the same numerical drafts with their digests, their usage record and the same fitting questions. It does not reauthor the programs. A single fit is used for all 36 evaluation journals.

## After publication

Use the SHA-256 of `release.lock` from a separate trusted copy as `RELEASE_SHA256`. Run in this directory.

```sh
python -B verify_transfer.py --inventory RELEASE_SHA256
python -B verify_transfer.py --check RELEASE_SHA256
```

The first command checks inventory and content digests. It cannot establish numerical agreement by itself. The second command repeats that check before and after six independent processes.

1. Rebuild every decision using only support data, and verify all 14 fields of each trace.
2. Recompute the necessary limits from recorded choices before loading any evaluation data.
3. Reconstruct the seven primary result files and recount journal comparisons.
4. Verify rank arithmetic, decisions, signed cells, all transitions, errors, sensitivity comparisons and direction criteria with a separate standard-library program.
5. Resample integer observations directly and verify every interval and one-sided bound.
6. Recover all contrasts from the pre-evaluation coefficient record. Check all 374 inequalities comparing the point estimates, topic estimates, three omission minima and five directional order statistics with the corresponding ceilings.

The verification sequence runs only the hard-coded analysis entry points. Content hashes detect a changed input relative to a trusted reference. Downloading the reference digest from the same untrusted source would not authenticate an archive.

## Preparing a release

Follow [the decision sequence](POLICY.md) and [evaluation order](EVALUATION.md). Include [the necessary conditions](POSSIBILITY.md) in the pre-evaluation commit. Use the pinned values below in separate processes. The analysis has no option to resample a bad assignment or replace a failed attempt.

```sh
python -B possibility.py --record EVALUATION_SHA256
python -B possibility.py --verify EVALUATION_SHA256
```

After the evaluation tables have been verified, create the publication manifest once with `python -B verify_transfer.py --record TRANSFER_SHA256 POSSIBILITY_SHA256`. This runs all six steps and requires byte identity before and after verification. Never treat a simulation as an observational result. The publication entry point checks the study's original writing, placement, projection and support digests and refuses a marked simulation.

[Source counts and exclusions](EXCLUSIONS.md) depend on protected records. The public numerical analysis permits independent reassessment from the projected observations. Identifying every review, rechecking the complete earlier article inventories and validating every textual citation require additional source material that is not bundled.
