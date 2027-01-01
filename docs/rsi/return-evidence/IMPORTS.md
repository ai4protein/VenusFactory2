# Historical identity checks in a separate process

After the [keyword correction](KEYWORDS.md), the reader finished all 28,545 metadata records. The historical identity check then stopped before an allocation could be computed. The log has SHA-256 `acabb81a5b5109a39ee7ce8896169c494f6ff59e5d5c85e03a767793bb783dbd`.

Two studies use a module called `screen_records`. Python reused the current module when loading the earlier study. The only discrepancy between the recomputed historical specification and its stored record was the history field. The current reader holds a tuple of exclusion categories. The [earlier reader](../adaptive-audit/screen_records.py) holds the digest of its historical inputs. Both files reproduced their original hashes.

Use [allocate_records.py](allocate_records.py) in a fresh interpreter for each allocation pass. Keep the current module bound to the new study. Release only its short import name before the historical study loads its own module. Check both absolute paths, identities, source hashes and the full earlier identity specification before invoking the unchanged allocator. The entry point refuses to run with a previously loaded identity scan or a changed reader. It does not revise any record, approved hash, alias, study role or threshold.

The [sampling specification](sampling_keywords.lock) still governs both passes. The additional import check is identified by the SHA-256 of `imports.lock`. Use that value for IMPORTS in the commands below. They require the archived inputs and do not query any service.

```sh
python -B -W error allocate_records.py --confirm IMPORTS
python -B -W error allocate_records.py --check IMPORTS
```

The navigation from the second reader to the original sample uses the sampling specification. The import check applies when reconstructing the archive of historical aliases, before any fitted model, new editorial choices or reference comparisons.
