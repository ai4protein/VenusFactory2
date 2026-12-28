# How much of a ranking improvement depends on the original choices?

A fixed editor increased the mean number of annotated papers found in
two reading positions from 1.536 to 1.589. Replacing earlier choices with
random pairs having exactly the same yield gave 1.593. The strongest single
ranking found 1.675. These results support the value of ordinary rank-label
associations but give no clear advantage to using the exact papers previously
selected. The two strongest fixed rankings both lost ground after editing.

The development study passed three of five [advance criteria](PROTOCOL.md).
No model calls were made and the external partitions remain unused. Each
comparison applies the same editor to a frozen target on an expanding
history. The four publication windows do not represent four generations
of progressively better editors.

## Design and sampling

We measured the number of papers carrying at least one entry in the
[DrugProt training index](https://doi.org/10.5281/zenodo.4955411) among
two selected from eight. The [annotation study](https://doi.org/10.1093/database/baad080)
defines the scope of these entries. Papers without entries can still
be relevant. No entities, relation classes or individual interactions
were evaluated. The [sampling plan](SAMPLING.md) gives attribution and
eligibility rules. Duplicate keys were counted over the full source
before filtering. Only two of 3,500 records were removed, both by
identifier match to the three earlier triage collections. This screen
cannot rule out exposure in other studies or model training.

All 3,498 remaining papers had a year and journal key. The
[calendar](coverage.json) contains 799 journal keys, of which the largest
accounts for 112 papers. Of 30 metadata requests, all succeeded. For
3,311 papers the normalized journal name supplied the key. Inconsistent
indexing can split or merge journals. Journal keys after 2000 were
assigned to eight disjoint streams, all sharing a common feature fit on
568 earlier papers. This retrospective grouping used publication volumes
across the full period. Neither annotation dates nor real reading decisions
are available.

After excluding 162 papers in incomplete pools, the [panel](flow.json)
contains 56 initial feedback pools and 290 subsequent assessment pools.
Of the 2,320 assessment articles, 1,478 had a qualifying entry. Nine pools
contained only annotated articles. The same 290 pools served all seven
parents. The 2,030 parent-pool comparisons are repeated measurements.

## What changed

The [editor](../../../src/agent/scientist/evidence_lab/reading_editor.py)
uses ranks from six text scorers. It computes which scorers preferred
missed papers or disfavored the errors in the chosen pair relative to
others in each set. It blends positive evidence with the parent weights.
Each edit transforms a parent directly. The 224 edits across windows,
streams and parents produced 199 distinct weight vectors. Of these,
192 were outside the seven starting vectors.

The table reports the mean number of annotated papers per two reads.
Means give equal weight to streams, assessment windows and parents.
All arms use the same assessment pools. Each of the two randomized
controls averages over 32 assignments. Positive differences favor
using the actual parent's feedback. Values are descriptive.

| Reference | Yield | Paired minus reference |
|---|---:|---:|
| Paired editor | 1.5894 | +0.0000 |
| Unchanged parents | 1.5357 | +0.0537 |
| Reassigned labels within decision sets | 1.5659 | +0.0236 |
| Simulated choices at the same yield | 1.5932 | -0.0038 |
| Next parent in fixed order | 1.5963 | -0.0069 |
| Other six parents, averaged | 1.5939 | -0.0044 |
| Best earlier parent in each stream | 1.6260 | -0.0365 |
| Supervised rank combination | 1.6340 | -0.0445 |
| Best fixed parent on the whole assessment | 1.6750 | -0.0855 |

Editing the parent altered 777 of 2,030 shortlists, replacing 798
reading positions. The new lists improved on 240 comparisons and
deteriorated on 112. In raw counts they gained 244 hits and lost 112.
These totals weight individual decisions equally. Later windows have
more decisions, so their raw contribution is larger than their weight
in the table.

| Window | Pools | Unchanged | Paired | Reassigned | Simulated choices | Supervised |
|---|---:|---:|---:|---:|---:|---:|
| 2005-06 | 40 | 1.6679 | 1.6643 | 1.6708 | 1.6845 | 1.7000 |
| 2007-11 | 42 | 1.6661 | 1.7060 | 1.6862 | 1.6974 | 1.7167 |
| 2012 | 72 | 1.4087 | 1.5159 | 1.4652 | 1.5152 | 1.5972 |
| 2013-15 | 136 | 1.4002 | 1.4716 | 1.4414 | 1.4758 | 1.5221 |

## Which criteria failed?

* Coverage passed. The smallest stream window contained five pools.
* Disagreement passed. In every assessment pool at least two parents chose
  different sets. Taking the best parent retrospectively in each pool
  would yield 1.9114. The equal parent had 8, 12, 13 and 29 correctable
  pools in the four feedback windows.
* Reassignment passed. Each shuffle moved labels in 421 to 474 of the
  497 correctable parent-pools. Relative to the paired editor, 37.3% of
  subsequent sets changed with equal weight per stream, window and parent
  (25,501 of 64,960 comparisons before weighting).
* Prediction failed. The paired editor beat the reassigned control in
  three windows and overall. After dropping each stream in turn, the
  advantage ranged from 0.0175 to 0.0289. However, the paired editor
  trailed the prespecified peer by 0.0069.
* Strength failed. Editing improved the equal parent by 0.0184.
  The best of the three prespecified uses of earlier labels, supervised
  rank combination, still trailed the best fixed ranking by 0.0410.
  Advancement required a lead of at least 0.0200.

The [matched-choice control](CONTROLS.md) replaced 103,530 of 112,000
historical draws, counting repeated histories. It preserved all rank-label
associations, the number of hits and the opportunity to correct each pool.
Subsequent sets differed from the paired editor in 20.7% of comparisons
with equal weight per stream, window and parent (13,322 of 64,960 before
weighting). The gain from actual choices
ranged from -0.0068 to +0.0008 when omitting one stream. A small point
difference does not establish equivalence. The simulated choices use
historical outcomes and cannot serve as a live ranking procedure.

## Post hoc decomposition

Each row compares an unchanged parent with the editor on identical
future pools. Two diagnostics also edit that same parent. One uses the
expected error signal under uniform randomization over pairs with the
same number of hits, holding all ranks and labels fixed. This expectation
describes the randomization. The actual parent chooses deterministically.
The other diagnostic uses the original signal minus that expectation.
All three gains use the unchanged parent as reference.

| Parent | Unchanged | Paired gain | Conditional gain | Residual gain |
|---|---:|---:|---:|---:|
| Title words | 1.4609 | +0.1086 | +0.0907 | +0.0536 |
| Abstract words | 1.6750 | -0.0324 | -0.0243 | -0.0310 |
| Title character triples | 1.5597 | +0.0334 | +0.0417 | +0.0158 |
| Abstract word pairs | 1.4750 | +0.0748 | +0.0829 | +0.0408 |
| Document structure | 1.3041 | +0.1853 | +0.2033 | +0.0612 |
| Joint linear score | 1.6665 | -0.0120 | -0.0149 | -0.0143 |
| Equal weights | 1.6087 | +0.0184 | +0.0013 | -0.0128 |

Consider one rank column with s selected positives and m overlooked positives.
For a correctable pool, uniformly sample a pair with s hits. The expected
rank of a selected positive, when present, is the mean rank over all
positives. The same identity applies to negatives and to unread papers.
The unselected term therefore has expected coefficient (6-m)/6 on the
positive-minus-negative mean rank difference. The selected term contributes
s/2. The conditional signal for the entire pool is

    ((6-m)/6 + s/2) * (mean positive rank - mean negative rank).

The signal is zero for pools without a possible gain. This calculation
retains the severity of the error and removes the identity of the chosen
pair within each yield class. Averaging before the nonlinear update
differs from averaging the yields of simulated updates. The gains do
not add. The [exact calculation](conditioning.py) was checked against
all possible labels and feasible yields for eight positions.

The conditional edit gained 0.0544 compared with 0.0537 for the actual
edit and 0.0162 for the residual edit. We also ordered the parents within
each stream using earlier yield alone, resolving ties by parent order.
The two earlier leaders gained 0.0044, the middle three gained 0.0278
and the trailing two gained 0.1419. Starting strength is one explanation
for why the average gain gives a poor guide to editing a strong ranker.
These [diagnostics](conditioning.json) were developed after observing
the results. No decision or threshold was changed.

## Reproduction

Use Python 3.12 or later with LF source files. From this directory the
following commands use only the standard library and the anonymous files.

```sh
python -B -E -S -W error -m unittest discover
python -B -E -S -W error evaluate.py
python -B -E -S -W error conditioning.py
```

[Verification](verify_tables.py) independently reranks each stored set
of weights and checks every cell of the [summary](summary.json) and
the decision to stop. The [replay](evaluate.py) rebuilds the weights
from the anonymous ranks, checks paired and reassigned updates with a
second implementation and compares all [choices](decisions.json)
byte for byte. The last command checks the separate decomposition.
[Bundle paths](bundle.txt) include the core module, its unit tests
and the two files from the earlier study used in source acquisition.

With public network access use new directories for each reconstruction.

```sh
python -B -E -S -W error inventory.py new-sampling
python -B -E -S -W error projection.py new-projection
```

Compare calendar and projection hashes with [sampling.lock](sampling.lock)
and [projection.lock](projection.lock). Metadata responses and request
times can change. Projection uses the committed calendar to keep that
source of variation separate. The [acquisition log](acquisition.jsonl)
records the initial metadata recovery. No model requests, failures or
model tokens arose in this pilot. The result does not support a change
to the production policy.
