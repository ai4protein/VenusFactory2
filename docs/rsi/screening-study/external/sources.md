# External screening inputs

This retrospective comparison uses content-level inclusion judgments from the CLEF TAR test sets and previously submitted Sheffield rankings. The [2017 Sheffield paper](https://eprints.whiterose.ac.uk/id/eprint/128574/1/paper_97.pdf) and [2018 Sheffield paper](https://ceur-ws.org/Vol-2125/paper_169.pdf) describe the retrieval systems. The run files come from a [versioned archive](https://github.com/ReemBinHezam/TAR_Stopping_Point_Processes/tree/709f8083af199e1be897dbb5e7a1e6eae835caf4/RunMultipleRankings/CLEFData/clef_runs). The [CLEF organizers](https://github.com/CLEF-TAR/tar/tree/dbc13d02bb3e2f8ebc90e62ff47f5eb591e5ca20) supply the judgments.

| Test set | Content judgments | Parent ranking | Proposed ranking |
| --- | --- | --- | --- |
| 2017 | [qrel_content_test.txt](https://raw.githubusercontent.com/CLEF-TAR/tar/dbc13d02bb3e2f8ebc90e62ff47f5eb591e5ca20/2017-TAR/testing/qrels/qrel_content_test.txt) | [Test_Data_Sheffield-run-1](https://raw.githubusercontent.com/ReemBinHezam/TAR_Stopping_Point_Processes/709f8083af199e1be897dbb5e7a1e6eae835caf4/RunMultipleRankings/CLEFData/clef_runs/2017/runs/Sheffield/Test_Data_Sheffield-run-1) | [Test_Data_Sheffield-run-2](https://raw.githubusercontent.com/ReemBinHezam/TAR_Stopping_Point_Processes/709f8083af199e1be897dbb5e7a1e6eae835caf4/RunMultipleRankings/CLEFData/clef_runs/2017/runs/Sheffield/Test_Data_Sheffield-run-2) |
| 2018 | [full.test.content.2018.qrels](https://raw.githubusercontent.com/CLEF-TAR/tar/dbc13d02bb3e2f8ebc90e62ff47f5eb591e5ca20/2018-TAR/Task2/Testing/qrels/full.test.content.2018.qrels) | [sheffield-general_terms.task2](https://raw.githubusercontent.com/ReemBinHezam/TAR_Stopping_Point_Processes/709f8083af199e1be897dbb5e7a1e6eae835caf4/RunMultipleRankings/CLEFData/clef_runs/2018/runs/SHEF/sheffield-general_terms.task2) | [sheffield-query_terms.task2](https://raw.githubusercontent.com/ReemBinHezam/TAR_Stopping_Point_Processes/709f8083af199e1be897dbb5e7a1e6eae835caf4/RunMultipleRankings/CLEFData/clef_runs/2018/runs/SHEF/sheffield-query_terms.task2) |

## Reproduce the inputs

Run these commands from the repository root with Python 3.10 or later. Use a local directory outside the checkout. For an offline check of the six existing files, run

~~~sh
python -B -m scripts.evidence_lab.fetch_screen_external ../screening-validation/clef-external --verify-only
~~~

To retrieve any missing files from the two pinned commits, run

~~~sh
python -B -m scripts.evidence_lab.fetch_screen_external ../screening-validation/clef-external
~~~

The [fetcher](../../../../scripts/evidence_lab/fetch_screen_external.py) checks byte counts and SHA-256 digests against the six input pins recorded in `cohorts.json`. It reports every file and exits with a nonzero status on any failure. Existing files are never replaced. Keep the original line endings. On POSIX hosts, downloads require a destination filesystem that supports hard links.

The seventh input is a local exclusion list. Place the original SYNERGY+ review directories under `../screening-validation/raw/`, each with its `labels.csv` and `works_*.zip` volumes. Include all reviews regardless of eligibility. Rebuild the list or verify an existing copy offline with

~~~sh
python -B -m scripts.evidence_lab.screen_exclusions --raw ../screening-validation/raw --output ../screening-validation/clef-external/synergy_excluded_pmid.txt
~~~

The [exclusion script](../../../../scripts/evidence_lab/screen_exclusions.py) combines PMIDs from 119 label tables and 121 archives. The resulting 317,878 lines have SHA-256 `8e089b8db1459020d9b603ee1b8bfa49b10a8d59cd3c5707d504bb393949a558`. Compare IDs numerically because the source preserves nine zero-padded PMIDs. No paper text, training-set judgments or model calls are needed for this comparison.

## Dependence between years

The [protocol](PROTOCOL.md) constructs review families across both years before exclusions. Two reviews are linked when they share at least 20% of the smaller candidate pool. Connected components define families. Two families occur in both year groups, even after removing records shared across topics. Missing PMIDs can also conceal overlap with SYNERGY+. Report years separately and avoid treating them as independent replications. These comparisons assess decisions between published rankings and cannot establish that the agent developed a new retrieval system.
