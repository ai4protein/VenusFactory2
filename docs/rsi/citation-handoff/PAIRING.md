# Identity closure and allocation of citation positions

Evaluate every scheduled response before selecting any pair. No model
or outcome value participates in this step. Keep the fixed
[article schedule](ARTICLES.md), [exclusion criteria](SCREEN.md)
and [transfer protocol](TRANSFER.md).

## Journals and authors

Reconstruct the original journal components from both complete frames
and the earlier preserved ISSNs. Add all serial links recorded by the
new article reader. Rebuild journal labels with these links in place.
Quarantine every component newly connected to any earlier pilot or
formal schedule. Also quarantine the whole component if two different
scheduled journals merge, even in the same period. Never replace them.
Recheck journal membership after pairing.

Compare author identifiers to every known earlier author signature.
Require separate author signatures within a pair and across all
selected papers, irrespective of role. The signature is a normalized
name or a reported ORCID under the same conditions as in the earlier
extractor. Missing signatures, name variants and homonyms limit the
coverage of this check. Do not infer coauthor identity.

## Works and evaluation targets

Create a graph of aliases, linking the signatures that refer to one
work. Include the earlier saved targets, each new valid bibliography
entry, and the source aliases calculated on the new article projection.
Include articles that do not have enough citation contexts. Never
connect all entries merely because they are cited together. Keep track
of components containing historical targets, projected citing papers
or keys of either complete metadata frame. All such components are
unavailable as targets. Exclude any candidate citing article that
shares a component with a historical target or a second projected
citing paper. Report separately the counts of these links.

The MED keys are comparable across both periods. DOI and title matches
can be checked across namespaces when the new XML supplies an alias in
each representation. There is no conversion between two differently
normalized digests alone. Unselected references in older bibliographies
are unavailable unless they were preserved target contexts. A work can
still appear among distractors in different bibliographies. These
checks cannot establish that any two papers are scientifically unrelated.

## Pairing algorithm

Process journals in schedule order. Visit each successive scheduled
article against all earlier ones in queue order. Compare only designs
with at least eight distinct contexts. Reject missing positions,
serial collisions, shared authors, previous targets and equal publication
dates. Assign A to the earlier date and B to the later. Visit each
article's contexts in ascending order of the SHA-256 digest of
`handoff/context/<MED>/<index>` with the article identifier and
zero-based decimal index. Resolve any digest tie by increasing index. For A retain the first
eight distinct eligible works. For B retain the first nine also
distinct from A. Skip targets previously assigned to any paper. Do not
move a difficult target to a different panel because of its outcome.

Select the first eligible pair. Only selected pairs reserve their
signatures. Do not reassign a pair after observing a later journal.
If a target is unidentifiable by MED or DOI, it still needs an eligible
title signature. Record intersection checks, unresolved identities,
and reasons for loss by the appropriate unit of observation.

Rank successful components in each period by the digest of
`handoff/role/` and the zero-based decimal schedule number.
Resolve any digest tie by increasing number. Apply the stated allocation
to this order. Use the fixed cyclic successor within each active batch
or assessment set as the donor for reassignment. Require distinct
journal components, one use of each donor and no self-matches. Keep
the fifth approval anchor separate from the four terminal anchors.
Reserve every assignment, unused early pair and failed attempt in the
public audit before opening any position.
