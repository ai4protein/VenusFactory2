# Decision rules on previously unassigned journal articles

## Primary question

Does feedback about the consequences of earlier decisions improve
the ability of a revision to learn from subsequent feedback? Retain
the [ranking, intervention and estimand definitions](../linkage-scale/DECISIONS.md)
from the earlier study. Fix the following implementation details for
the new [calendar](SAMPLE.md) and [assignment](IDENTITY.md). No prior
article pairing, feedback, returned draft or inference is reused.

Each of 661 journal components has two panels of twelve titles.
One query consists of the indexed heading terms from one paper.
The candidate titles come from its own panel. Ties receive expected
reciprocal rank. Within a component, hold the order of candidate titles
fixed for that panel, independently randomized for the second panel.
Commit the 17 true positions separately before scoring. The initial
string in the commitment format, `linkage-scale`, names the shared
encoding. The second field binds each position to this study's unique
design digest. Use a fresh private 32-byte nonce per query. The roster,
source and analysis files are bound to the design in advance.

Use the [same twelve features](../linkage-scale/scale_features.py),
[eight rankers](../citation-feedback/retrieval.py) and fixed 24 method
triples. Fit the conditional logit once on the first 20 components.
Retain the other individual scores and reciprocal rank fusion. The
independent scalar implementation must reproduce all 1,618,128 feature
values and verify all 11,237 commitments. This audit may compare private
positions against the permutation. It may not evaluate utility. Replay
the full identity and role assignment in this step. The public
reconstruction record must agree before any evaluation.

## Information timing

| File | Count | Use |
|---|---:|---|
| early | 6,464 | Fit and the first four teaching waves |
| teacher | 1,536 | Separate fifth wave after first cohort eligibility |
| support | 2,028 | 24 complete adaptation sets and 12 positions on each target |
| extra | 137 | One separate fifth approval anchor per target, only if eligible |
| test | 548 | Four outcomes per target after all decisions are locked |
| unused | 524 | Non-target fifth anchors, never used |

Only the early opening can establish eligibility. Require the
[original screens](../citation-feedback/CAPACITY.md) on 320 assessment
components at both levels. Reconstruct every per-wave count and
paired contrast with a second implementation using only the
authorized early materials. Decompose tied restore opportunities by
the same rules as the earlier study. Ties remain in every assigned
denominator. An ineligible screen ends this study.

Writers receive only the anonymous numerical feedback for their own
history. The full inventory, verification and opening processes remain
offline. The local Codex launcher runs separately, with no access to
article projections, earlier requests or private openings. Freeze the
exact packet interface, software, schedule, prompt, CLI preflight and
receipt checks before the first reservation. A launch probe carries no
research prompt. Refuse to dispatch after any unresolved launch error.
The [feedback definition](../citation-feedback/MEMORY.md), [three
histories](../linkage-scale/WRITERS.md) and [eligibility rules](../citation-handoff/TRANSFER.md)
apply without change. Use eight blocks, three arms, four generations
of offers and one conditional fifth. Each arm receives one opportunity
per block and generation, with local Codex requesting gpt-6.3-astra
and ultra effort, one turn, 1,200 seconds and no tools or retries.
Require reconciled metering and report model and effort observation
separately from the request. Equal opportunity does not imply equal
realized token use. Retain every timeout, invalid proposal and
missing usage field.

## Decisions and interpretation

A proposal may change the credit, partition, weight, choice and
approval expressions. Keep the common root, the two levels of
[authority](../citation-feedback/GOVERNANCE.md) and all fixed
comparators. Apply the [53 contrasts](../citation-feedback/ANALYSIS.md)
and the [four fifth-round contrasts](../citation-handoff/SUCCESSOR.md)
in one family with a one-sided tail of 0.05/57, including when G5
is unavailable. Use the unchanged 50,000 paired draws and seed
729053 with separate writer, component and crossed analyses.
Keep the original magnitude thresholds, minimum of six positive
block means, all single-deletion checks and the requirement for
positive adjusted lower bounds in each analysis. Retain the
prespecified performance, error, alternative metric, authority,
reversal, held-triple and feedback sensitivity analyses. The first
four generations must qualify independently of the fifth. No late
result may alter the chosen scope.

Commit the analysis and verification software before releasing
ordinary support. Mask terminal matrices and require identical
precommitted actions with those matrices removed at input. The
additional anchor, when authorized, must precede the final decisions
and remain disjoint from all four scored queries. Require independent
numerical reconstruction and all commitment checks. A stop leaves
later outcome files closed. These safeguards are local, without
external custody. A successful result would concern this historical
linkage task, conditional on the calendar, learning cohorts and
provider. It cannot authorize changes to a deployed agent.
