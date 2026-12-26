# CLEF TAR 2019 screening inputs

The [CLEF organizers' repository](https://github.com/CLEF-TAR/tar/tree/dbc13d02bb3e2f8ebc90e62ff47f5eb591e5ca20/2019-TAR) supplies the four content-level test judgment files and eight Sheffield submissions. All links below refer to commit `dbc13d02bb3e2f8ebc90e62ff47f5eb591e5ca20`. The [2019 proceedings index](https://ceur-ws.org/Vol-2380/) identifies the participating groups.

## Obtain and verify the files

First follow the [2017 and 2018 source instructions](../external/sources.md) to obtain the earlier test inputs and rebuild `synergy_excluded_pmid.txt` from all SYNERGY+ review directories. The prior collections identify candidate papers and review families to exclude.

Run the following command at the repository root. The first directory receives the four 2019 judgment files alongside the earlier inputs. The second receives the eight rankings.

~~~sh
python -B -m scripts.evidence_lab.fetch_screen_2019 ../screening-validation/clef-external ../screening-validation/clef-next
~~~

For an offline check of the twelve 2019 files, run

~~~sh
python -B -m scripts.evidence_lab.fetch_screen_2019 ../screening-validation/clef-external ../screening-validation/clef-next --verify-only
~~~

The [fetcher](../../../../scripts/evidence_lab/fetch_screen_2019.py) pins each URL, byte count and SHA-256 digest. It checks files individually, retains existing files and exits with a nonzero status on any failure. Preserve the original line endings. Verification reads bytes only and does not combine judgments with rankings.

## Input coverage

All four [test collections](https://github.com/CLEF-TAR/tar/tree/dbc13d02bb3e2f8ebc90e62ff47f5eb591e5ca20/2019-TAR/Task2/Testing) contribute to the overlap check. The [Sheffield submission notes](https://github.com/CLEF-TAR/tar/blob/dbc13d02bb3e2f8ebc90e62ff47f5eb591e5ca20/2019-TAR/participant-runs/Runs/University%20of%20Sheffield/run_description.txt#L11-L32) describe the same four runs for two collections. The baseline uses BM25 with the review title and terms from its search query. The three expansions derive terms from the training portion using chi-squared, log likelihood or the odds ratio. The notes support describing these as training-derived rankings. They cannot independently establish whether the implementations consulted any test labels. The other two collections lack this matched set of expansions.

| Sheffield files | Topics | Topic–PMID pairs per run | Pairs after identifier exclusions per run |
| --- | ---: | ---: | ---: |
| [DTA](https://github.com/CLEF-TAR/tar/tree/dbc13d02bb3e2f8ebc90e62ff47f5eb591e5ca20/2019-TAR/participant-runs/Runs/University%20of%20Sheffield/DTA) | 8 | 30,521 | 18,465 |
| [Intervention](https://github.com/CLEF-TAR/tar/tree/dbc13d02bb3e2f8ebc90e62ff47f5eb591e5ca20/2019-TAR/participant-runs/Runs/University%20of%20Sheffield/Intervention) | 20 | 41,996 | 36,999 |

All eight files cover the complete candidate ID set for each corresponding topic. Positions within each topic are consecutive from one, with no duplicate positions or PMIDs. The last column counts records before eligibility filtering. It removes every PMID shared across 2019 topics or present in the earlier CLEF or SYNERGY+ PMID lists. It also removes families linked to earlier CLEF test sets by a common topic identifier or at least 20% overlap relative to the smaller unfiltered pool. Topic `CD011686` recurs from 2018. Topic `CD012233` shares 123 of the smaller pool's 472 records with `CD010339` from 2017. Incomplete identifier mappings can leave residual overlap.

## Why the Padua comparison was excluded

The [Padua submission notes](https://github.com/CLEF-TAR/tar/blob/dbc13d02bb3e2f8ebc90e62ff47f5eb591e5ca20/2019-TAR/participant-runs/Runs/University%20of%20Padua/readme.txt) describe a BM25 baseline at multiple thresholds. The notes mention abstract judgments and do not establish label independence for the baseline. The following files were inspected for identifier coverage and cutoff conventions only. They are excluded from the twelve inputs.

| Optional source file | Bytes | SHA-256 |
| --- | ---: | --- |
| [baseline_bm25_t100](https://raw.githubusercontent.com/CLEF-TAR/tar/dbc13d02bb3e2f8ebc90e62ff47f5eb591e5ca20/2019-TAR/participant-runs/Runs/University%20of%20Padua/baseline_bm25_t100) | 5,247,549 | `b4487aee783cdab8773fd18caec708985c66dcbc10f0fd90aeecbc007db7c7fb` |
| [baseline_bm25_t1500](https://raw.githubusercontent.com/CLEF-TAR/tar/dbc13d02bb3e2f8ebc90e62ff47f5eb591e5ca20/2019-TAR/participant-runs/Runs/University%20of%20Padua/baseline_bm25_t1500) | 5,343,929 | `34b1c0e5a64e60a03a2e7c9575efdc3cf835f3431087ad78e79ddfbd9cc8d4f9` |

Both files contain 82,421 rows. Both omit PMID `26740994` from topic `CD011558`, a record retained by the identifier exclusions. Both have `NA` in the PMID field at line 65,919, position 62 of `CD012164`. These are different topics. The missing record cannot be inferred from that row.

For each topic longer than the stated threshold, the second column marks position 101 in the first file (30 topics) and 1,501 in the second (18 topics). The two files agree through the first 100 positions or the end of a shorter list. Beyond that prefix, 71,561 positions differ across 26 topics. Consequently the two thresholds cannot be treated as interchangeable complete rankings.
