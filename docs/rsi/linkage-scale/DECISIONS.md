# Decision learning with larger journal assessment sets

## Scope

This study tests whether earlier decisions help an agent revise its
decision rules in a retrieval task. The task is to match a record's
controlled subject headings to its indexed title. The [sample](SAMPLE.md) and [allocation](IDENTITY.md)
fix the calendar, exclusions, candidate panels, query order and author
signatures. The [earlier linkage study](../heading-link/STOP.md)
did not have enough erroneous restorations to evaluate feedback. The
[citation study](../citation-feedback/STOP.md) and its
[transfer study](../citation-handoff/STOP.md) concerned a different
retrieval endpoint. All three outcomes stand. No earlier answer, draft
or feedback is available to the new writers. Previously seen works
and selected author signatures are used for exclusion only. All
earlier reserved positions stay closed.

Require all 165 scheduled parts, a second private reconstruction of the
allocation, exactly 500 early components and at least 128 later ones.
Each journal component contributes two disjoint panels of twelve
records. Each panel uses its own titles as candidates. The queries are
the heading lists of the first eight A records or first nine B records
in the prespecified order. A title can be a plausible alternative
without being the title of the indexed paper. Interpret all scores as
linkage accuracy within these panels.

Within each wave the size of the early assessment set increases from
20 to 80. There are still 20 fitting components and 16 learning
components per wave. The previous failure motivated this sample size
change. The new screen uses fresh data, and does not provide an
unselected replication estimate across repeated attempts. A new
failure ends this experiment. We will not collect additional parts to
rescue either screen.

## Inputs and conventional methods

After the identity check, independently permute the twelve candidates
of every panel using system randomness. Keep this order fixed across
all queries in that panel so reverse ranking is defined. No permutation is
transmitted to a writer. Each true position is committed separately
with its journal, side, query, design identifier and a fresh private
32-byte nonce. The six opening files are private until their designated steps. The early file contains the traditional sixteen
positions of components 0 to 403. Teacher covers the corresponding
sixteen positions of components 404 to 499. Support provides all
sixteen positions for components 500 to 523 and the A panel plus
four B anchors for every target. Extra and test are disjoint and hold
only the fifth B anchor or the last four B outcomes for each target.
Unused contains the 524 non-target fifth anchors and stays closed.
Store a one-time private permutation record and
separate opening files. Publish only the anonymized numerical inputs to ranking
and the commitments before any opening. The allocation digest and exact sample size
are fixed in the design lock before the first draw. If there are N
journal components, there are 17N commitments. The six counts in
order are 6,464, 1,536, 384 + 12(N - 524), N - 524, 4(N - 524) and
524. Each of the 17N queries contributes twelve features for each of
twelve candidate titles. A failed allocation ends the study before any
order is drawn.

Reuse the equations in [the similarity implementation](../citation-feedback/similarity.py)
without fitting new features. Place the first ten major heading words
nearest the boundary, using the reversed primary list as the left input
and the other words in their stored order on the right. Distance refers
to the rank in this constructed list, with no interpretation as distance
in prose. Use as background the words occurring in at least three of
the twelve different candidate titles. This background is computed once
per panel independently of the match. Validate the scale and shape of
all twelve similarity columns. Neither a year, journal, author, external
identifier nor the association between headings and a candidate title
is a feature.

Use the [eight conventional rankers](../citation-feedback/retrieval.py).
The six individual scores are BM25 on all heading words, TF-IDF cosine,
the distance-weighted score, character similarity, word Dice and BM25
on the ten priority words. Add reciprocal rank fusion and the conditional
logit. Fit the latter exactly once on the 20 early fitting components
using the original 200 iterations, step of 0.30 and penalty of 0.03.
All methods share these coefficients throughout. Ties receive their
expected rank utility, with the original per-query rounding.

## Timing and eligibility

Each A panel supplies four initial and four audit queries. B supplies
four approval anchors, one distinct succession anchor, and four later
outcomes, in that order. Use the first and last groups of four in B for
the ordinary method and approval evaluations. Omit the succession
anchor in fitting, teaching, adaptation and the original four approvals.
Neither terminal features nor answers may inform an action.

1. Commit the assignment and the numerical protocol. Generate each
   permutation and commitment once. Reconstruct all matrices, openings,
   and commitments independently of the first write before committing
   their manifest. Validate each public shard by name, digest, order,
   shape and scale. No assessment of accuracy takes place at this step.
2. Open only the fitting and first four teaching waves. On the 320
   early assessment components require the original [capacity conditions](../citation-feedback/CAPACITY.md)
   at both levels, including opportunities, errors, reassignment and
   evidence reuse. Use all four learning batches of four
   components and the 80 assessment components in each wave. The
   threshold is 0.005 mean reciprocal rank (MRR). Insufficient capacity
   stops all authoring and all later openings. No substitute set or
   alternate threshold will be used on this sample.
3. If eligible, lock the four-wave authoring protocol, literal prompts
   and software. Require 96 terminal receipts, one in each assigned
   slot. Require the delivery and token checks below. Only then release
   the fifth teaching wave for a possible 24 additional requests.
4. Fix the resulting scope of inference, archive, decision software,
   sensitivity analyses and independent reconstruction before any late
   opening. Open only ordinary support in the 24 adaptation components
   and A plus the first four B anchors in the late assessment components.
   The fifth assessment anchor is released separately only if the
   additional cohort qualifies. Before terminal disclosure publish the
   action files, their digests and the authority audit. Recompute decisions
   with terminal matrices removed and require bytewise equality. Check
   all terminal commitments and independently reconstruct all numerical
   contrasts before interpreting the results.

Earlier studies can share journal components with this sample. The
journal and author exclusions refer to the declared units of linkage
and signature matching, not to definitive identity or complete
historical novelty. Panels A and B can share their boundary year.

The private openings are local procedural controls without an
independent custodian. Publication dates order the historical sample.
The heading labels come from the later baseline and cannot establish
that the index was available at the time of publication.

## Intervention

Use eight blocks of three independent histories. In each block and
generation give the same opportunities to a matched history, a history
with reassigned later outcomes, and a history with all feedback absent.
The rotation is the cyclic successor in each learning batch and
assessment set. Preserve all previous own submissions, failures and
reports within a history. The submitting system can change the
[credit, partition, weight, choice and approval expressions](../citation-feedback/MEMORY.md)
with the same starting rule and expression language. The 24 method
triples, conventional rankers and evaluation interface remain fixed.
A proposal cannot introduce arbitrary code. Decisions to install, keep
or restore a program use the [governance rules](../citation-feedback/GOVERNANCE.md)
at both levels. The fifth offer uses the additional fresh anchor,
with the incumbent, its actual immediate predecessor if available and
the offered successor.

Use a new series of local Codex requests for gpt-6.3-astra with ultra
reasoning in each arm. Assign one 1,200-second opportunity per slot,
three histories in parallel within a block. No tools, shell, continuations
or retries. Preserve the response, time, token fields, declared and
observed provenance, and every failure. Equal opportunities do not
ensure equal token use or model realizations. A missing return consumes
its slot. Use the [previously specified acceptance criteria](../citation-handoff/TRANSFER.md)
for delivery, including complete reconciled input, output and total
tokens, no critical integrity events and at least four valid proposals
per arm per round and 24 per arm over G1-G4. G5 requires at least six
valid proposals in each arm. A failure in the first four waves stops the
experiment. If delivery fails only at the fifth wave, retain the four
eligible waves and omit all fifth-round claims. A shared integrity
failure stops both analyses. No later answer can affect this choice.

## Tests of improvement

Apply the [original 53 contrasts](../citation-feedback/ANALYSIS.md)
and the [four additional tests of the successor decision](../citation-handoff/SUCCESSOR.md)
to this endpoint under their fixed definitions. Keep the [transfer
plan's single family of 57 tests](../citation-handoff/TRANSFER.md)
and the one-sided tail probability 0.05/57 even when fifth-round
results are unavailable. Use 50,000 paired resamples with the specified
seed, with writer blocks, journals and crossed resampling. Include
all chronological differences from the common root through G4. Retain
all submitted programs, failed proposals, carries, ties and unused
authority in the intended denominators. Compare each history under
linked adaptation, reassigned adaptation and no adaptation. The effects
of a revised rule, its ability to use correctly linked feedback, and its
authority over later decisions are distinct estimands.

Before opening early labels, require a matching [reconstruction
record](scale_review.py). Verify input source integrity and repeat
the full private allocation from its projections. Recompute every
feature independently with a second scalar implementation. Check
every opening across files, including unused positions, against the
private permutations and public commitments. This consistency check
does not reveal retrieval scores to the analysis process. Commit
the manifest and the independent record before early disclosure.
The gate must reject a missing or mismatched review. For support on
later targets, replace terminal matrices with empty slots before the
rankers run. For the final audit, remove their contents at input as
well, and require identical decision files. Use the specified seed
729053 and 57-test denominator for the full family. The old 53-test
quantile routine does not implement this change.

Keep the same effect thresholds and deletion and block checks. Use the
same sensitivity analyses, including reversed ranking, alternative
metrics, held triples, reused and reassigned evidence and the complete
record of rejection, acceptance and restoration errors. Any success
claim requires the original full claim and all four successor tests.
Report negative and uncertain results and the stage of any stop. A
change in this benchmark alone cannot establish improvement in other
scientific tasks or justify a production policy change.

The reassignment for target evaluation forms one cycle. An observation
and its donor cannot be counted as independent draws. The diagnostic
that borrows the next target's evidence is descriptive only. This
restriction does not change the comparison of the three regimes on
the same target with feedback reassigned inside the separate support
batches. Resampling targets and writers conditions on the fixed
training and adaptation sets, calendar, prompts and provider.

Report the numbers of components with tied and separated boundary
years. Describe prior journal representation using the indicators in the
allocation separately from the article exclusions. These indicators
are pooled by phase. Derive bounds on target overlap by allowing any
of the 24 support components to carry the flag. Do not infer the
indicator of a particular target from these totals.
