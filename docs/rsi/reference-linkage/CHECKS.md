# Checks before retrieval

These faults occurred before any requests in their respective stages.

- Calendar development. Two of the first 13 tests failed when a function named `http` shadowed the module used to classify transient errors. The reader was renamed and the 13 tests passed. Both revisions remain in the history.
- Identifier reconstruction. The first integrated discovery pass stopped before it ran the tests. Importing the older screen changed the module lookup order and selected the previous project's `test_frame` instead of this project's tests. The newer entry point now restores its import path immediately after loading the historical reader. The earlier locked reader and its checksums remain unchanged. Regression coverage checks where the module was resolved.
- Structural pilot development. All 48 tests passed, but four mock HTTP errors emitted resource warnings on finalization. The fixture now closes the mock files explicitly, as the actual request client does before raising the exception. No article had been requested.
