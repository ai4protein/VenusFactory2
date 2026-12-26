# A pilot on the prominence of indexed topics in protein literature

**The development sample failed the decision-support requirement.** With the lexical predictor, only three journals contained a trial in which continuing after withdrawal would have increased terminal loss. Six were required. No new language model requests or evaluation on the two reserved sets were made. The design, collection and analysis code is for offline experiments only.

## What changed

The editor is a saved [arithmetic program](../../../src/agent/scientist/evidence_lab/salience.py). It maps a given predictor's past calibration errors to an adjustment of its probabilities. A different expression can decide whether to try that change, then decide after the trial whether to keep it. A measurement of the value of an edit can therefore be separated from a measurement of the decision to retain it. The pilot used fixed procedures and fitted numerical controls only. It contains no positive or negative evidence about improvement over generations.

[NLM](https://dtd.nlm.nih.gov/ncbi/pubmed/doc/out/250101/att-MajorTopicYN-c.html) distinguishes major and secondary topics of indexed papers. Both receive a heading. The target is conditional on knowing which headings were assigned. An article's failure to appear in a list is never treated as a negative. A secondary topic can be relevant to a question. This study does not test discovery, literature relevance to a scientific hypothesis or experimental conclusions.

The [sampling plan](SAMPLING.md) preceded the first request. The [allocation](DESIGN.md), [development test](DEVELOPMENT.md), independent roster check and scoring code are in local Git commit `0fcc838`, recorded during acquisition, before outcome analysis. The programs had been tested with simulated data. There was no external preregistration.

## Sample

The [request log](metadata.jsonl) covers 26 searches and 289 metadata requests with no recorded failure. All monthly unions reconciled with the yearly counts. Two eligibility implementations agreed on article membership. Exclusions applied to 2,192,856 previously encountered identifiers and 1,939,929 available normalized title keys. The [inventory](inventory.json) includes all venues before allocation.

| Publication year | Returned | Prior ID | Prior title after ID check | Eligible after all checks |
|---|---:|---:|---:|---:|
| 2011 | 27,174 | 7,472 | 21 | 19,142 |
| 2016 | 24,695 | 6,423 | 17 | 16,611 |

Only 194 journals could supply a full block in at least one year. A journal could contribute to at most one partition. The [allocation](roster.json) excluded other records and incomplete blocks. No earlier predictor was reused. Both parents were fitted on the same 9,187 publications from 2,009 smaller journals. Development included 3,408 papers from 60 other journals in 142 complete blocks. One journal supplied 36 of these blocks. Each journal received equal weight. Two groups of 67 other journals each supplied 2,184 and 3,912 reserved papers. The two reserve groups share no documents or journals. Of their 5,056 and 6,556 distinct headings, 4,568 and 5,624 respectively also occur in training or development. The 6,096 reserved articles therefore cannot be described as independent biological topics. The [routing file](routing.json) binds the four private projections with separate digests.

## Which actions can be checked?

The fixed rule applied one quarter of the estimated optimal adjustment in each stratum. It entered a trial on a positive initial gain and retained the edit if the two observed gains summed to a positive value. The results below are on development only. Counts of journals with a positive or negative terminal gain can overlap.

| Predictor | Decision | Blocks | Terminal mistakes | Journals with positive gain | Journals with negative gain |
|---|---|---:|---:|---:|---:|
| Descriptor adjusted | Refuse | 58 | 34 | 18 | 17 |
| Descriptor adjusted | Withdraw | 14 | 7 | 6 | 6 |
| Descriptor adjusted | Accept | 70 | 24 | 28 | 17 |
| Lexical | Refuse | 58 | 32 | 19 | 13 |
| Lexical | Withdraw | 14 | 9 | 7 | 3 |
| Lexical | Accept | 70 | 23 | 31 | 19 |

A positive terminal gain means the edit would lower the squared probability error. Withdrawing such an edit is a terminal mistake. Nine of 14 withdrawals with the lexical predictor were mistakes. The other five were correct but occurred in just three journals. On the adjusted predictor both directions were represented in exactly six journals. A comparison of errors on 44,467 individual topic assignments would overstate independent support.

The equal counts of the three actions conceal 48 disagreements across the 142 blocks. Only four of the withdrawals coincide. Rows below give the adjusted predictor's decisions, and columns give the lexical predictor's decisions.

| Decision | Refuse | Withdraw | Accept |
|---|---:|---:|---:|
| Refuse | 39 | 4 | 15 |
| Withdraw | 6 | 4 | 4 |
| Accept | 13 | 6 | 51 |

## The same rule can have different value across predictors

The [fixed comparisons](support.json) and the [additional leave-one-journal-out diagnostic](diagnostic.json) use basis points of Brier reduction. A point denotes 0.0001. Averaged over B and C, the parent Brier loss was 0.130039 for the adjusted predictor and 0.172282 for the lexical predictor. The proposal column scores all changes on C whether or not selected. The deployment column averages actual savings on B and C. Forced continuation uses the same admission decisions.

| Predictor and editor | Proposal | Deployment | Forced continuation |
|---|---:|---:|---:|
| Adjusted, quarter | 5.231 | 5.619 | 5.104 |
| Adjusted, fitted linear | 2.960 | 6.597 | 5.297 |
| Lexical, quarter | 15.691 | 11.731 | 11.893 |
| Lexical, fitted linear | 23.898 | 16.188 | 16.794 |

On the adjusted predictor the fitted procedure produced less useful unfiltered edits than the quarter rule, yet earned more after the trial decision. On the lexical predictor its unfiltered edits improved more, but withdrawal reduced the value of trials by 0.606 basis points. These are descriptive comparisons on shared development folds. They do not demonstrate that a particular decision is optimal for a new journal.

The linear fit used all other development journals, with complete removal of the focal journal from fitting. The in-sample fit on all 60 journals had scored 7.086 and 27.873 on proposals. The gap compared with the held-out scores illustrates why selecting favorable in-sample results would be misleading. The outcome-informed optima in the diagnostic use information unavailable to the decision maker. They are not feasible performance estimates.

## Implication for the next design

Under an illustrative binomial model where a journal contains the rare decision outcome with probability 0.05, the chance of seeing it in fewer than six journals out of 60 is 0.921. At 0.025 the chance in 420 journals is 0.048. The [planning calculation](planning.py) concerns one event, not power for an improvement claim. The failure led to a new sampling frame. It did not change the minimum or authorize opening this pilot's assessment sets.

## Reproduction

Use Python 3.12 or later and NumPy with the repository root and its src directory on the module search path. In this directory run the following offline checks. The independent calculations of the support test, in-sample comparisons, decision pairing and the two featured leave-one-out comparisons use the standard library alone. The other diagnostic grid fits and outcome-informed optima are replayed with NumPy.

~~~sh
python -B -S audit.py
python -B -S check_support.py
python -B -S check_diagnostic.py
python -B support.py
python -B diagnostic.py
python -B planning.py
python -B test_acquisition.py
python -B test_parents.py
~~~

From the repository root also run `python -B -m pytest -q tests/rsi/test_salience_policy.py`. The [anonymous panel](development.json) supplies one array per predictor, with the number of blocks per journal, paired coefficients for eight half periods by three strata and the absolute losses for six assessment half periods. It omits article identities, subject names and labels. Synthetic tests verify the coefficients against direct article-level calculations.

To reproduce the private acquisition, keep the sibling directory layout of the [earlier inventory](../editor-support/availability/README.md). Run history.py, census.py, records.py, screen.py, split.py, split.py --partition, parents.py, support.py --private and diagnostic.py --private in order using Python. Only census.py and records.py make requests. The original was collected in December 2026. Later source snapshots, XML metadata, Unicode tables and fitting libraries can differ. Compare all hashes before claiming an exact replay. No assessment scoring command is part of this pilot. Do not distribute raw records, individual judgments or private identifiers.
