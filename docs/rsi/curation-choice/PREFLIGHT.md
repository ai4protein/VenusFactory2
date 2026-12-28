# Preflight checks

The initial local transport check stopped at the digest comparison in
`catalog-review/adapter.py` before any writer invocation. The Windows
checkout had translated LF to CRLF in shared files, including the three
pinned delivery modules. Each differed from Git only in line endings. No
pin or validation was relaxed. Restoring exact Git bytes changed the
physical method fingerprint in the first development export
(`aa6de854c4d33b61b1c2d3fc134285241911bd368520678aa6a4d62556903dcb`).
Its method digest was
`6e144af4b3083b3bf33b9de956fcb7aae3eb81d3381f8f2063157d86f0e1d738`.

Rebuilding from the same eight input files reproduced the download
receipts, numerical development panel, opportunity screen and both blind
forecast commitments exactly. The corrected
[development export](development.lock) has digest
`a8bd695491d50a912f18554afa47bee615ac191c805bdfd59dbd28af00151c11`.
An independent parser and classifier in [verify_corpus.py](verify_corpus.py)
reconstructed all projections without either test-label file. Both runs
used the same design and article selection. Neither supplied a second
sample. Use LF endings on every platform.
