# Two retrospective sampling plans stopped before scoring

Neither group of publications could support its planned comparison. The incoming XML included topic indicators. We checked their completeness, retained no new assessment labels, performed no outcome scoring and made no model requests for these inventories. They do not estimate improvement, harm or equivalence.

## Protein titles in English-language publications

The [census](ERA.md) found 66,513 different records across 1980 to 1989. All 130 annual and monthly searches reconciled. None of the identifiers appeared in more than one year. Both period totals cleared the initial count constraint after removing earlier identifiers. The 374 metadata requests all succeeded without retries. The [eligibility screen](ERA_METADATA.md) tested presence and completeness of subject indicators without retaining how any heading was designated.

| Sequential accounting | 1980 to 1984 | 1985 to 1989 |
|---|---:|---:|
| Distinct identifiers | 26,414 | 40,099 |
| Removed by earlier identifier | 1,559 | 4,980 |
| Candidates after identifier screening | 24,855 | 35,119 |
| Removed by earlier title | 33 | 83 |
| Removed by repeated title or DOI | 80 | 127 |
| Removed by completion year | 155 | 260 |
| Removed by earlier development or assessment journal | 16,640 | 23,800 |
| Removed by heading requirements | 2 | 0 |
| Remaining articles | 7,945 | 10,849 |
| Of these, in journals shared across periods | 6,980 | 8,866 |

The bottleneck arose before splitting the two periods. Even counting every eligible journal, including previous training or survey exposure, only 58 and 80 journals had at least 24 articles. Both numbers are below the requirement of 120. Setting aside the 822 journals with eligible articles in both periods reduced the counts further.

| Journal population | Earlier journals with at least 24 papers | Later journals with at least 24 papers | Earlier papers from smaller journals | Later papers from smaller journals |
|---|---:|---:|---:|---:|
| All eligible before removing shared journals | 58 | 80 | 4,850 | 6,381 |
| All eligible after removing shared journals | 5 | 7 | 763 | 1,679 |
| Also absent from earlier training | 5 | 7 | 672 | 975 |
| Also absent from known prior surveys | 5 | 0 | 601 | 296 |
| Minimum for each period | 120 | 120 | 2,500 | 2,500 |

The strict set contained 803 papers from 215 journals and 296 from 122 journals. Seven complete blocks from five journals in the earlier period cannot form even one set of three independent source and three independent target journals. No earlier evaluation was reopened. The upper bounds depend on the available fingerprints. Historical renamings or missing aliases can conceal overlap.

The [search receipts](era_census.json), [prior inventory](era_screen.json), [projection receipts](era_receipts.json) and [capacity counts](era_capacity.json) retain the public audit trail. Two implementations agreed on each layer before and after removing shared journals. The [public verifier](era_verify.py) can check arithmetic, hashes and request accounting without the private records.

## Publications outside English

For the [separate language question](LANGUAGE.md), three [count requests](language.json) returned 12,589 records for 1980 to 1999, 13,288 for 2000 to 2019 and 25,877 for their union. The implied intersection is empty. Even before any exclusions, the two periods fell short of the planning bound of 25,684 per period by 13,095 and 12,396 records respectively. This larger constraint refers to an optimistic precision scenario for one contrast. The earlier 120-journal constraint was a feasibility screen for a pilot.

We stopped at these counts. We did not request individual identifiers, combine the periods, or treat translated titles as tests of reading the original publication language. The field definitions and limits of interpretation follow [PubMed documentation](https://pubmed.ncbi.nlm.nih.gov/help/) and the [NLM note on title translations](https://www.nlm.nih.gov/pubs/techbull/so15/so15_non_english_language_titles_pubmed.html). These snapshots use data provided by the US National Library of Medicine. NLM does not endorse this analysis.
