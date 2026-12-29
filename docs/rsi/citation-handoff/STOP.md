# Feasibility of citation retrieval across journals

Each journal component had to supply two articles published on
different dates, with eight eligible citations in the first article
and nine in the second. The [calendar screen](YEARS.md) retained only
2022 for the later period. Of the scheduled components, 27 of 220
(12.3%) in 2018-2021 and 63 of 423 (14.9%) in 2022 supplied an eligible
pair. Neither period met its [minimum](TRANSFER.md). No pairs were
allocated to study roles. The study therefore provides no estimate of
learning or of a fourth-generation rule's ability to judge its
successor.

| Period | Scheduled | Fewer than two available articles | Two or more but no eligible pair | Pairs | Required | Shortfall |
|---|---:|---:|---:|---:|---:|---:|
| 2018-2021 | 220 | 178 | 15 | 27 | 36 | 9 |
| 2022 | 423 | 334 | 26 | 63 | 128 | 65 |

## Article accounting

Of 260,871 metadata records, 41,166 came from an incomplete 2023 and two
failed the date checks. Of the 219,703 remaining records, 10,800 met
the metadata criteria. The schedule included 220 early components and
all 423 eligible late components.

Of 2,159 article requests, 2,152 completed. The seven transport failures
are included in the 372 articles without projections. Another 1,150
contributed identity information alone. Of 637 initially eligible
articles, 92 matched earlier author signatures and four shared authors
with prior selections, leaving 541 available for pairing.

The 90 pairs contained 180 citing articles and 1,530 distinct cited
works. The [additional identity check](RECHECK.md) found matches in the
earlier index for 502 cited works (32.8%) and no citing articles. These
counts describe the recorded matches. The overlap in cited works
limits claims of novelty. A match need not imply earlier assessment.

## Sensitivity to selection order

With the same schedule and history exclusions, 423 - 334 = 89 later
components retained two or more articles. Only four later articles were
excluded for sharing authors with earlier selections. Each could add
at most one eligible component. Even before imposing the citation
constraints, the corresponding upper bound of 93 is below 128. This
descriptive calculation was added after screening. It does not rely on
an alternative pairing or any retrieval scores.

The [public check](handoff_stop.py) verifies the projected inputs,
denominators, stopping decision and absence of transfer and successor
writer ledgers. Run `python -B -E -S handoff_stop.py --public` from
this directory. The [paired assignments](pairs.json) and
[review](identity_review.json) remain available. The earlier
[interrupted authoring experiment](../citation-feedback/STOP.md)
has a separate delivery record and stopping decision.
