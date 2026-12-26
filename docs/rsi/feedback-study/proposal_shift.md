# Why the advantage of visible feedback narrowed at G3

Across eight pairs of paths, the mean advantage of proposals made with visible trial history fell from 1,329 (SE 1,139) at G2 to 404 (771) at G3. Both arms moved towards zero. Mean gain fell from 808 to 364 with visible history and rose from −521 to −40 with masked history. The paired change in the gap was −925 (624).

All values are in units of 10⁻⁶ Brier loss. Proposal gain is the parent’s 2025 loss minus the proposed procedure’s loss, before the admission decision. The gap is visible minus masked gain. All paths retained their parents at both generations.

| Task | Change with visible history | Change with masked history | Change in gap |
|---|---:|---:|---:|
| A, references | 0 (0) | 0 (0) | 0 (0) |
| A, supplements | +17 (33) | +508 (1,098) | −491 (1,111) |
| B, references | −39 (91) | +1,046 (732) | −1,085 (800) |
| B, supplements | −1,755 (2,252) | +369 (253) | −2,124 (2,278) |
| Equal-weight mean | −444 (563) | +481 (333) | −925 (624) |

Panel B supplements accounted for 57% of the observed narrowing. With visible history, one draw switched from a constant to a joint partition of query group and title length. The other switched from a colon indicator to a constant. For panel B references, the change was concentrated in the masked arm. Its second draw switched from a constant to a joint partition of query group and colon use.

Five of the 16 paths changed the selected partition. Their contribution to the pooled change was −832 (615), compared with −93 (65) from the other eleven. A separate calculation averaged the six orders of replacing the selected partition, title-length cutoff and smoothing parameter between the two fitted predictors. Their respective contributions were −869 (630), −71 (50) and +15 (21). These are two ways of describing the same change.

This post hoc analysis used the [locked study](PROTOCOL.md) without further tuning. We averaged repeated differences for each of 600 articles before estimating standard errors across 348 journals. Omitting one journal at a time gave changes from −1,087 to −807. The two draw-specific changes were −709 (1,089) and −1,141 (702). The estimates are conditional on these draws and remain imprecise.

[Full paired estimates and selected partitions](proposal_shift.csv) can be reproduced with `python -B -m scripts.evidence_lab.proposal_shift`. The CSV uses unscaled Brier units.
