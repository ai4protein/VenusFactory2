# Reconstructing journal and work identities

Use the [fixed pairing order](PAIRING.md) on the [complete-year sample](YEARS.md).
The two layers of linkage serve different purposes.

Journal components include every serial and venue key recovered from
the available metadata. An article's newly recovered serials can join
two previously disjoint journals. This check includes short articles
that supplied identities but no design. All members of a joined
schedule are ineligible. A component that was present in the previous
index but never sampled may remain eligible.

A work is a connected component of aliases. Each old target, new
citing article, new bibliography entry or indexed work contributes
one group of aliases. A newly discovered alias can connect records
outside its own paper. The flags in `linkage.works.flags` are sums of
1 for any historical target, 2 for an indexed work and 4 for a new
projected source. A target must have flag zero. Flag zero alone does
not establish independence from other research. Never assign the
same work to two positions.

Apply the [metadata exclusions](SCREEN.md) again when the XML links
are available. Count historical target matches, multiple projected
citing papers and multiple matching metadata rows separately. A citing
article must have one metadata record even if a later alias revealed
the duplicate. Count all causes before discarding a conflicted source.
The articles missing a projection cannot contribute XML-only aliases.
Author exclusions cover the recoverable signatures in both frames.
A normalized name can merge different people or miss spelling variants.

The flow counts cover all scheduled journals and papers. Screen papers
in a journal against preceding selections before searching for the
first admissible pair. The comparison counts stop with that pair.
The same work among distractors can occur more than once. A retained
work cannot previously have served as a known target or citing paper.

## Reproduction

Freeze the procedure before selection. Run the private reconstruction
only after checking every scheduled receipt. The program refuses to open
the private directories of citation positions. It can hash or parse
feature files to recover the identity fields. Only those fields enter
the filter. The public projection omits the identities and passes
a separate schedule, dimensions, allocation, count and rotation check.
The private check recomputes the full selection. Both checks are
necessary for this run. If either part of the eligibility minimum is
missed, the output has no allocation. No citation positions may be
opened. For this sample the writer requests will also wait for the
final pair count to avoid consuming calls on an ineligible evaluation.
