# Independent record linkage with more assessment journals

Courtesy of the U.S. National Library of Medicine. These records
describe historical indexing. More recent or accurate information may
be available. No endorsement is implied.

## Rationale and scope

An [earlier development screen](../heading-link/STOP.md) failed
before any writer could be evaluated. In four independent batches
only four of 80 journal components exhibited an erroneous decision
to restore a selector. Only seven components exhibited any restoration.
The principal constraint was the number of independent errors, even
though the raw decision count was large. The assessment unit is a
journal component. More decisions on the same articles would not
solve that problem.

This is one prospective, larger study on previously unused articles.
It has the **same endpoint, conventional methods, root policies,
resolution, eligibility checks and feedback batch size**. Each wave
now has 80 separate assessment components instead of 20. The first
four waves therefore contain 320. Neither the thresholds nor the
teaching examples can be tuned on this new sample. To illustrate
the range of possible outcomes, an independent Bernoulli model for
at least eight components with an error gives the following
probabilities. The calculation is about event coverage alone. It
ignores dependence, temporal changes and all other eligibility checks.
It does not estimate power for a learning effect.

| Hypothetical event probability | 80 components | 320 components |
|---:|---:|---:|
| 1.0% | 0.000002 | 0.016303 |
| 2.5% | 0.000893 | 0.548809 |
| 5.0% | 0.046592 | 0.991310 |
| 7.5% | 0.250478 | 0.999971 |
| 10.0% | 0.554444 | 1.000000 |

Fix one schedule before acquisition. If either level again fails the
[capacity rules](../citation-feedback/CAPACITY.md), stop this line
of sampling. Do not draw a replacement cohort, pool in prior
development errors, add anchors, reduce the minimum or run writers.
All prior stops remain in the study accounting. This schedule makes
no claim of an independent choice of hypotheses following those
screens.

## Acquisition and question

Use the 165 odd-numbered parts from 225 to 555 inclusive **except
359** of the [NLM 2026 baseline](https://ftp.ncbi.nlm.nih.gov/pubmed/baseline/),
in increasing order. No overlap with the 84 earlier parts or the
three calendar probes is allowed. Confirm the actual content hashes
too. File numbers are sampling indices, not years. This is a
systematic sample, not a census. Use the identical [reader and
field projection](../heading-link/SAMPLE.md), with the years
1980 through 1999 for learning and 2000 through 2006 for subsequent
transfer. Require the same manual indexing, English-language record,
Proteins branch, literal exclusions, title, author, journal and
descriptor criteria. For each new query, link controlled headings to
the record's title within a panel of twelve distinct articles from the
same journal component. The truth is the bibliographic pairing and
other titles can be scientifically relevant. None of these measures
assesses a biological intervention or the value of a scientific idea.

Retain every attempt, failure, companion and content receipt. Enforce
the prior download limits, status rules, checksums and spacing.
No raw XML, abstracts or author names are written to disk. Retain
the same restricted local projection as in the first sample.
Require the complete schedule. Resume only after verified, completed
parts. Do not access reserved answers or prior writer outputs.

## Exclusions and fixed roles

Reconstruct prior identity and journal inventories following the
[exclusion rules](../heading-link/IDENTITY.md). Additionally exclude
article matches to **all records** in the 84 older parts by MED,
available PMC, either title normalization or DOI. Include the journal
identities of all 84 parts in the linkage graph. Compare recovered
author signatures to all selected articles in the earlier study,
including unused articles in the selected panels. Prior author
exclusion outside that study is limited to the available citation
signatures. Check duplicates even against ineligible new rows.
Exclude a duplicate on both sides. No author signature, article or
journal component can occur in two roles here. Journal components can
overlap historical samples. No independence from all previous
journals or potential model pretraining is asserted. Keep all these
checks independent of retrieval scores.

Reserve exactly 500 early components. Fit on 20, then form five disjoint
waves of 16 feedback and 80 assessment components. In each learning
wave, feedback arrives in four groups of four components. After four
waves the fifth stays closed until the conditions for transfer are
met. Reserve 128 to 320 later components, of which 24 are for adaptation
and the remainder for terminal assessment. Each component has two
panels of twelve articles and supplies eight A queries and nine B
queries. Keep the extra B anchor separate. The article selection order,
position blinding, fixed controls, writer budgets, masking, error
definitions and staged checks must be fixed before use. The
[earlier decision specification](../heading-link/DECISIONS.md)
defines the reference controls. A complete allocation and independent
numerical reconstruction must precede any early evaluation. No
position is available to a writer before all early checks pass.
