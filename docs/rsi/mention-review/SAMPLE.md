# Repeated identifiers in a paper

A curator has marked names in a title and abstract. On reaching the
sixth marked name, should a lookup for an additional record be expected?
We ask for the probability that the name shares its database identifier
with an earlier mention in this paper. The database and the definition
of a name depend on the source. The task concerns annotation decisions.
It does not test whether two molecules are identical in nature.

This is a separate test of [strategies developed for revision alerts](../revision-transfer/README.md).
We fix the question and sampling rules before acquiring article files,
selecting a policy, observing the development results of the source
experiment or requesting any of its drafts. At design time we read
the published corpus descriptions, file lists, formats and public
examples. We have no counts of eligible or positive cases. The source
experiment must meet its own [requirements](../revision-transfer/ADMISSION.md).
Begin collection only after it qualifies for writing. If writing or
independent verification fails, record the stopping point. Never replace
a draft or choose a history using performance on either task.

## Population and access

Use titles, abstracts and mention annotations in two public resources.
Keep the original source group and split for every article. Never copy
individual articles, names, identifiers or raw replies into the public
results. No language model receives material from either corpus.

- [NLM-Gene](https://doi.org/10.5061/dryad.dv41ns1wt) contains 550
  articles selected for difficult annotation. Use the two lists and
  [BioC XML files at NCBI](https://ftp.ncbi.nlm.nih.gov/pub/lu/NLMGene/).
  Reserve the original 450 training articles for fitting the common
  reference forecasts. Evaluate on the 100 test articles, subject to
  the exclusions below. The [study](https://doi.org/10.1016/j.jbi.2021.103779)
  describes the selection and adjudication.
- Use the [full MedMentions release](https://github.com/chanzuckerberg/MedMentions/tree/14578232bb6cdf290fea9dd7fee60a3e01ee6fd5/full)
  with 4,392 articles. Its 2016 PubMed sample covers a broader population.
  Use all three official splits for external evaluation only. Record
  each split and report the official test subset separately. Do not fit,
  select or revise anything on this corpus. Its
  [annotation scheme](https://arxiv.org/abs/1902.09476) uses UMLS concepts.
  This differs from NCBI Gene identifiers. An estimate on these articles
  cannot be compared directly with a leaderboard for entity recognition.

The [NLM-Gene deposit](https://api.datacite.org/dois/10.5061/dryad.dv41ns1wt)
and the [MedMentions release](https://github.com/chanzuckerberg/MedMentions/blob/14578232bb6cdf290fea9dd7fee60a3e01ee6fd5/README.md)
specify CC0 for the datasets. Retain credit and provenance for both.
Read only the listed files, one at a time, with at least two seconds
between requests. Use at most four attempts per file, respect a longer
server delay and keep a receipt for each attempt. Verify all file
digests before reuse. Stop on a missing or conflicting document, an
inconsistent partition or a mismatch between file and article identity.

## Separation from prior work

Before any outcome calculation compare the projected titles and
PubMed identifiers of both complete collections together. Connect
articles sharing any key. Include the Unicode, ASCII and legacy title
keys of [the previous reader](../revision-transfer/source.py), with and
without removal of markup, and the [MED key](../reference-linkage/reading.py)
of the decimal PubMed identifier. Run a union algorithm and an independent
traversal. Exclude entire connected components containing multiple source
records or meeting any of the following conditions.

1. An identity key matches any of the [24 previous inventories](../revision-transfer/history.json).
2. A key matches the new revision study's full contact query, including
   all follow-up periods and rejected or unused articles.
3. A key matches the MedMentions example exposed in the public format
   documentation (PMID 25763772), the corpus papers by title or identifier, or any
   additional worked example inspected during method development.
   Also exclude the NLM-Gene methods paper (PMID 33839304), the two
   BioRED methods papers (35849818 and 39126204), and the BioCreative
   and GNormPlus methods papers (22151929 and 26380306).
   Record these exclusions before computing outcomes.

Do not equate record separation with absence from model pretraining.
Some older inventories have titles but no PubMed identifiers. A title
change without a shared identifier can escape this check.

## What counts as a mention

Use the title followed by the abstract. Accept contiguous, nonempty
annotations with verified character offsets and one unambiguous positive
identifier. For NLM-Gene use gene or gene product annotations linked to
a single NCBI Gene number. For MedMentions use spans with type T116
(amino acid, peptide or protein) or T028 (gene or genome), including
multi-type entries, and a single concept identifier. Report coverage
of T116 among transfer cases. Neither source defines a protein-only
population.

Collapse identical intervals with the same identifier. Drop ambiguous
intervals, including those with more than one eligible identifier.
Ignore unlinked, discontinuous or out-of-scope entries and count these
reasons. Check agreement with the source text before using an interval.
Stop on any unexplained mismatch for an otherwise eligible span. In
order of increasing start and then decreasing length, keep the earliest
span that does not overlap a retained span. Keep repeated strings.
Discard a span if its normalized text has no letters or digits.

Require six such mentions. Use exactly the first six. For j = 2 through 6,
the flag is one if the identifier at j has appeared anywhere in positions
1 through j − 1. The reference facts in the episode are the flags at
positions 2 through 5. The target is the flag at position 6. The
forecaster sees no identifiers. It may use only the covariates defined
in [the analysis](ANALYSIS.md) and the four completed flags. Each article
provides a single target. Each target's support is entirely within that
article. Mention boundaries come from the corpus. This conditions the
task on recognition and does not measure end-to-end extraction.

## Stopping and timing

Require at least 120 fitting articles and 30 of each flag value across
their five positions, 50 evaluation articles in NLM-Gene and 120 in
MedMentions. These minima are feasibility checks. They are not a power
calculation. Retain all qualifying cases, including exact surface
repetitions and unseen spellings. Do not inspect test prevalence to
decide whether to proceed. Do not change a floor, position, corpus or
rule if coverage is low.

Separate the fitting flags, the four support flags and the information
needed to recover the last flag. The last identifier cannot enter the
fit, menu or any decision. Compute no evaluation flag until both
prediction implementations agree and the forecast records for all
histories and both sources are frozen. Retain all failures. No result
changes the decision to score the revision study or the policy in use.
