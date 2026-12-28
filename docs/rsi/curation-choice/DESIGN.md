# Learning which literature screen to approve

## Question and scope

In the preceding [journal forecast](../return-learning/README.md) the writers
revised a numerical forecast and an article-level rule. A fixed procedure
approved or undid the revisions. Here the agent writes the **approval rule**.
Three text classifiers compete for the same reading queue. Every decision
has a current version, a proposed replacement and an available predecessor.
We observe what all three would have cost on separate articles even after
declining a switch. No procedure has access to a test judgment at decision
time. This is a retrospective assessment of literature screening.

The units are fresh approval episodes with fixed version histories. The
history of the approval program evolves. The classifier menu stays fixed
across episodes so the rules face the same choices. This design cannot test
retraining a classifier after a switch or introducing a new fourth version.

## External judgments

The [BioCreative III ACT organizers](https://doi.org/10.1186/1471-2105-12-S8-S3)
describe expert classification of abstracts for protein interaction curation.
The [BioCreative II IAS organizers](https://doi.org/10.1186/gb-2008-9-s2-s4)
describe an earlier selection and the revised 677-document test collection.
We use the files distributed with a [later comparison](https://doi.org/10.1186/s12859-020-03673-5)
at a [fixed revision](https://github.com/dqshuai/text_classification-of-biomedicine/tree/c2aee2fba42ad8b7e5fc491570cfd7bbc9dc1e9c).
These labels indicate curation relevance. They give no answer about any
specific interaction or biomedical intervention.

Feasibility inspection before this design included format, published counts,
file digests, identifier multiplicity, field completeness, label alphabets and
journal sizes. No classifier training, article scoring, screen or audit
comparison informed this design. The raw files are public. Sealing here
refers to procedure and program commitments before held scoring. The original
articles may overlap other work or model training. We have no global article
exclusion certificate. Neither of these label sets was used for policy
scoring in the preceding documented studies we found.

Direct access to the BioCreative site gave HTTP 403 and the legacy mldata
download returned a 58-byte error page. Other availability checks included
HTTP 403 for the BioGRID archive and NIST PM 2019/2020 files and rate limits
on GitHub tree queries. A read-only Git directory listing located the above
publication archive. Do not substitute another archive on download failure.
Archive bytes must match sources.json. Distribute only anonymous numerical
projections, code and source receipts. Never send text, labels by article,
identifiers, feature vocabulary or names to a writer.

## Screen versions

Combine the clean IAS positive and negative training files (omit the separate
noisy positives) and the ACT training file only for purposes of creating the
three versions. Drop **all** occurrences of duplicate PMIDs, normalized titles
or normalized abstracts across all training, development and test files.
Normalize using runs of lowercase ASCII letters and digits, with spaces as
separators. Exclude empty titles and abstracts. Fit the predecessor to IAS
training, the current version to pooled training and the proposed replacement
to ACT training. This models updating a screening collection, then asking
whether to retire the older examples. The version history is constructed for
this comparison. None of the versions was previously in production.

Each classifier uses the same presence model. Tokenize title and abstract
separately into distinct lowercase ASCII words of at least three letters.
For each field retain tokens in at least five training articles. The weight
is the log ratio of add-one smoothed document frequencies in the two classes
(each denominator is that class size plus two), clipped to [-2,2].
Sum weights of present title and abstract features, dividing by the square
root of the number matched, with zero for no matches. Use logistic link with
an intercept log(1/3) fixed for all versions and all tasks. Round positive
probability to the nearest thousandth, half up. No test-dependent fitting,
vocabulary, class weighting or threshold search. This compact comparator
family is not intended as a state-of-the-art classifier benchmark.

## Allocation before outcomes

Use the largest 24 ACT development journals that each retain 36 papers.
Use NLM journal identifiers. Break size ties using the SHA-256 order of
`break|journal`. Reorder those 24 by the digest of `wave|journal`. Six
journals per wave, four waves, each journal supplies three separate episodes.
For ACT evaluation use only official test papers in other journals, up to
three complete episodes for each journal. A source journal can occur in
classifier training. For IAS use the revised official test set with complete
disjoint episodes in a single randomized order. Its source field is masked.
Use UTF-8 SHA-256 order of `paper|PMID` within each pool. Publish no IDs.
Keep incomplete remainders out. Require at least 40 held ACT journals and
40 IAS episodes, and all 24 development journals. IAS intervals will
describe variation among blocks in this benchmark only. Dependence between
articles in a journal cannot be excluded.

An episode has 12 papers. Four screen all versions and eight give follow-up
costs. The first four cannot enter the follow-up. Primary cost is the mean
Brier loss times one million, rounded half up separately in each phase.
Lower wins, ties resolved in order current, proposal, predecessor. Secondary
utility counts relevant papers among the two highest audit forecasts, ties
by the original hash order. Each version has exactly two reading positions.

Before requesting programs, require that every version wins the screen and
wins the audit strictly in at least three development episodes each. For
each switch require at least two cases of a switch selected on screen then
strictly harmful versus current, and at least two missed switches where the
audit strictly favors that switch over the screen choice. At least three
of four waves must have all three screen winners. Require at least one
actual change in development choice from adding winner-specific historical
residuals to screen gains using only previously closed waves. Do not filter
individual test episodes on opportunity or outcome. If development fails,
record the failure and open no test judgments for scoring.

## Comparisons to lock before requests

Start three independent lines and run four revisions using matched real,
mispaired and example-free feedback. At most 39 single-attempt local Codex
requests for gpt-6.3-astra at ultra effort. Shared starts, same schema,
same timeout of 720 seconds and tools disabled. Record actual tokens,
failures and service telemetry gaps. Keep the parent after an invalid revision.
No substitute request. Use the next valid submitted rule directly to avoid
using an external selector to pick a favorable generation.

A writer gets its prior program and only its own permitted development data.
Shuffle the entire vector of follow-up losses among the 18 screens of each
wave in the mispaired arm. Marginal audit means are preserved. Conditioning
on the screen winner remains testable. The example-free writer sees no
examples. Cross the resulting programs with intact, empty and permuted
development memories. Evaluate fixed screening, each fixed version, historical
average audit, global correction and winner-specific correction. Include
separate negative controls for removing adoption and reversion feedback.

Require improvement in realized follow-up cost, improvement in the value of
history at fixed opportunity, advantage over mispaired and example-free
writers, and evidence across successive revisions and both collections.
Report every step and every failure. Differences in article prevalence or
selection between collections preclude attributing transfer differences to
time alone. A gain on a single collection or a single lineage cannot support
a general claim. No production policy may change on the basis of this test.
