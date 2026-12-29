# Disjoint information sets

Freeze this allocation during collection. Its only inputs are eligible
journal component numbers, assigned before article requests, and
membership from [the collection procedure](COLLECTION.md). Rank each
period separately by the SHA-256 order in [masked.py](masked.py).
If fewer than 84 early or 128 late components qualify, stop before
opening any answer. These minima guard against empty waves. They
are not a power calculation. Numerical precision for a specified
effect and a separate feasibility assessment are required.

* Reserve 20 early components for fitting conventional comparators.
  Assign the rest cyclically to four authoring waves. In a wave of
  size N, take four successive learning batches of size
  min(4, floor(N/8)) followed by N minus four batch sizes for assessment.
  Each wave has at least eight learning and eight assessment journals.
  No author can revisit an earlier assessment set with a new submission.
* Reserve four ordered batches of six late components for adaptation.
  All remaining late components are terminal subjects. Both allocation
  and order stay fixed across arms, submissions and writer blocks.
  Retain even components where all available actions will tie.

## What the public data can verify

The [extractor](project_mask.py) projects selected contexts onto
anonymous matrices using the private allocation mirror. Each JSON
line is a journal component and its two ordered lists of eight
[matrices](SIMILARITY.md). Hash-ordered rows are candidates within a
paper. Matrix dimensions must agree with the receipt for that paper.
The reader checks dimensions, row types, scaling, file boundaries,
order and byte digests. It excludes all article, author and target
identifiers. Publish the assignment and matrix commitments before
any answer is used in an analysis.

[Public verification](open_keys.py) distinguishes three releases.
For any complete paper, a random nonce and a list of candidate
indices in extraction order open the hash recorded at acquisition.
The eight positions in the membership file select the analysis
targets. The nonce has no authentication purpose or identity content.

1. Training opens only the early period. Within an allocated wave,
   score only the incoming program and its history for author feedback.
   Reserve the later period throughout fitting and all writer calls.
2. Observation opens the late adaptation sample. Among test subjects
   it opens the earlier paper and only four selected positions on
   the later paper. A local exporter validates that paper's sealed
   file in memory but omits the nonce and every other answer. The
   output interface cannot pass them to a decision function. Record
   all actions before terminal release.
3. Terminal opens the remainder. Verify that the complete paper
   opens its original commitment and that all four previously
   disclosed positions match. This public check is deferred until
   this stage. The script never reports a concealed alternative on
   an integrity failure.

The separation is procedural on one machine. It does not establish
independent custody. Reproduction from numerical matrices and keys is
separate from independent verification of author disjointness and
document parsing, which require a new extraction or controlled access.
Neither a digest nor a code revision is an external trial registration.
