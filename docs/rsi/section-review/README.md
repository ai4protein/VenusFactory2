# When a better probability score changes the review decision

Two simple methods try to find a mention in the Results section of a structured abstract. On 920 papers the later-position method had the lower mean Brier loss (0.12179 versus 0.12321) but answered 16 fewer papers correctly (753 versus 769). It missed 35 more papers with a target occurrence and correctly declined 19 more without one. The loss averages errors over mentions within each paper. The reviewer needs just one correct selection or a correct abstention.

**The review policy comparison remains inconclusive.** Choosing by the last window's answer count rather than its Brier loss gave an estimated 0.76 more correct answers per 100 papers in the last two windows (paired journal bootstrap 95% interval -1.85 to 3.37). The policies are fixed. Neither can revise its own rule. This pilot measures opportunities for future learning, not recursive improvement.

## Sample and fixed methods

The March to June 2026 [flow counts](coverage-20744caa060c.json) cover 14,301 records. After filtering, 6,714 articles remained in 1,272 journals. Of those journals, 1,147 lacked enough articles in one or both periods. Ten more did not allow strictly separated dates. The remaining 115 supplied four two-paper windows each. In 110 journals, both target-present and target-absent papers occurred. The centers are relative positions in a flattened abstract. The exact functions and filters are in [the protocol](PILOT.md).

| Center | Correct out of 500 present | Correct out of 420 absent | Abstentions | Overall accuracy | Mean Brier |
|---|---:|---:|---:|---:|---:|
| 0.55 | 322 (64.4%) | 283 (67.4%) | 393 | 65.76% | 0.19702 |
| 0.65 | 412 (82.4%) | 357 (85.0%) | 424 | 83.59% | 0.12321 |
| 0.75 | 377 (75.4%) | 376 (89.5%) | 472 | 81.85% | 0.12179 |
| Always empty | 0 (0%) | 420 (100%) | 920 | 45.65% | 0.41288 |

## Outcomes on the next two papers

W0 provides the first evidence. Only W1 to W3 earn credit in the review comparison. The main pair (0.65 and 0.75) made different selections on 197 of these 690 papers. We repeated each path with the starting method exchanged. Counts below average the two orientations within each journal, hence the half counts. Keeping the incumbent throughout and always deploying the alternative have identical averages by construction. The bootstrap samples 115 journals with replacement 10,000 times, keeping both orientations and every window of each journal together.

| Follow-up | Keep or always switch | Last answer count | Last Brier loss | Count minus Brier per 100 (95% interval) |
|---|---:|---:|---:|---:|
| W1, 230 papers | 198.5 | 201 | 200.5 | +0.22 (-1.96, 2.39) |
| W2, 230 | 190.5 | 193 | 190 | +1.30 (-2.17, 5.00) |
| W3, 230 | 184.5 | 185.5 | 185 | +0.22 (-3.26, 3.91) |
| W2 and W3, 460 | 375 | 378.5 | 375 | +0.76 (-1.85, 3.37) |
| All three, 690 | 573.5 | 579.5 | 575.5 | +0.58 (-1.38, 2.54) |

In W1 to W3, always using 0.65 scored 576 and always using 0.75 scored 571. Selecting a fixed method separately for each journal **with hindsight** gives 623. Choosing afresh with perfect knowledge of each two-paper outcome gives 639. Only 16 additional correct answers separate those last two hindsight bounds. A strong fixed choice per journal is therefore an important comparator. No policy can assume the journal's best method is known.

Neither sensitivity comparison favors a general advantage for direct feedback. In W2 and W3 the differences per 100 for 0.55 against 0.65 and 0.55 against 0.75 were -1.85 (-3.48, -0.22) and -0.65 (-3.15, 1.96), respectively. These use the same papers. The intervals are descriptive without simultaneous coverage.

## What changed a decision?

Counts here are raw decisions across both orientations. Each rule made 690 decisions, each applying to **two** reports. A benefit or harm means a strictly higher or lower next-window answer count than the alternative. A tied total can conceal differences between the individual answers.

| Decision | Direct benefit / harm / tie | Proxy benefit / harm / tie |
|---|---:|---:|
| Install | 22 / 13 / 63 | 38 / 40 / 140 |
| Reject | 87 / 78 / 318 | 45 / 37 / 161 |
| Roll back | 5 / 3 / 6 | 19 / 23 / 61 |
| Retain | 20 / 18 / 57 | 25 / 19 / 82 |

The two rules arrive at different opportunities. Forcing installation for W1 and deciding on W2 gives a shared comparison of 230 oriented cases. The direct rule reversed in 36 cases (8 beneficial, 5 harmful, 23 tied). The proxy reversed in 105 (18 beneficial, 21 harmful, 66 tied). Among actual unforced paths, 36 distinct journals had at least one non-tied rollback outcome under either rule. A win for 0.65 occurred in 51 journals, a win for 0.75 in 47, and both in 16 over W1 to W3. This clears the development screen of 20, 20, 12 and 12 for directional wins, both signs and informative rollback. It does not establish statistical power.

The [recount](RECOUNT.md) identifies a specific question for future experiments. Of 690 oriented decisions, the two rules made different choices 229 times. Only 89 differences changed the next count. Of those, 77 followed a tie in previous answer counts with unequal losses, eight followed a tie in both measures, and four followed opposing strict rankings. Their respective contributions to the direct rule's net advantage were +10, -2 and 0 answers before halving for the two orientations. When the rankings strictly conflicted, the net contribution was zero. The main uncertainty is whether a small probability difference justifies acting on otherwise tied evidence.

## Scale for a future trial

This is an illustrative calculation after examining the data. The late-window differences per journal, in units of one eighth, were -4, -2, -1, 0, 1, 2, 4 in 1, 9, 11, 69, 14, 9, 2 journals respectively. The sample standard deviation is 0.14077 in proportion units. For a single fixed pair under a two-sided normal approximation at 5% with 80% power, use the ceiling of ((1.960 + 0.842) times 0.14077 divided by the planned difference) squared. A two percentage point shift would take about 389 independent journals at that variance. Different policies can have very different variances. Repeated agent writers and shared papers require their own design and uncertainty calculation. Future work must separate the effect of receiving evidence from changing the rule that interprets it.

## Offline reproduction

From this directory, use Python 3.12 or newer with line endings preserved as LF. The [window summaries](panels-54010941767b.json) contain no article text or identifiers. Columns for each method are hits, correct abstentions, total abstentions and the two-paper sum of losses rounded to 12 decimal places. Methods are ordered 0.55, 0.65, 0.75, always empty. Pairwise disagreement counts follow index order (01, 02, 03, 12, 13, 23). [Full estimates and all action counts](review-91436a2b30e1.json) can be regenerated and checked without network access.

```sh
python -B -E -S -W error -m unittest discover
python -B -E -S -W error replay.py 54010941767b8d18dcd2528875225f84378182bfface622b9a0960f6ba7cd338
python -B -E -S -W error recount.py 91436a2b30e1e8319831913a4fb798865f5e8c84a4a0c5b6a6c70274aefbf754
```

## Scope and reproducibility

This is a noninterventional test of document navigation in English structured abstracts. For a subsequent reading step, return one instance of the word protein or proteins from the Results section, or abstain if none of the matched instances comes from that section. The target comes from [structured abstract headings](https://www.nlm.nih.gov/bsd/policy/structured_abstracts.html) mapped to a section category, not expert appraisal of the substance of the paper. The XML label is never fed to the predictor. Articles with no matches are ineligible. No article text is released here.

All windows use [PubMed record creation date](https://pubmed.ncbi.nlm.nih.gov/help/#crdt), with PubStatus set to entrez. This is a retrospective selection of active journals with early and late observations, with exclusions informed by the full period. It cannot reproduce the exact publication or availability timeline. Some journals may report related research. A handful of very similar papers can pass the collision checks. Books contribute only their identifier to collision checking. The combined input digest covers coordinates, labels and sorting information for retained papers. An edit preserving those inputs may leave this digest unchanged.

The [first protocol](CAPACITY.md) stopped at 52 of 64 required journals. The [second protocol](PILOT.md) extended the periods and used disjoint later months. For that scan, the first local commit pinned the methods after acquisition had started and before the aggregate outcome was available. This was a local plan, without external preregistration. The [independent arithmetic check](RECOUNT.md) was specified while the scan was running. All aggregates are exploratory. No model writer was called for either screen. No training tokens, deployed policy changes or additional generations of self-improvement are attributed to these measurements.

## Acquisition and failures

The initial catalogue query was separate from both screens. Its broader field coverage does not establish the presence of a literal match. The first screen stopped twice before completing. PubMed adjusted an initial search length request. A later response contained a book alongside journal articles. Both validation failures were retained, then the request limit was set to 9,999 and book identifiers checked before excluding the records. A synthetic input-order test also failed in the second protocol because it reused tie breakers across dates. Sorting input for the checksum by the full date and tie breaker resolved the discrepancy. It did not affect window selection.

Reacquisition is optional. Run scripts from this folder in a clean working copy. The source is a live index and counts and labels can change. Only the pinned aggregates reproduce the reported measurement. The acquisition scripts use the public [E-utilities service](https://www.ncbi.nlm.nih.gov/books/NBK25499/?report=printable). Check [NLM's terms](https://www.nlm.nih.gov/databases/download.html) before collecting new data. The methods load only public metadata and abstracts for local computation, with no article content in the outputs or sent to a model. Use `python -B -E -S catalogue.py` for the January and February screen and `python -B -E -S pilot.py` for the March to June screen. Neither is part of the offline test command.


Local acquisition ledgers are kept separately. There were 3 successful catalogue probes, 48 successes and 2 failures in the first screen, and 106 successful requests in the second. All four final search memberships matched the initial sets in the second screen. Ledger SHA-256 digests follow in that order.

```
9da2501c9dc42d56979c85fa2f73d60f22e6c31aacbeced810198895aa6af8ae
8ab8c4a2755d6eeea97bbb221244b371ec3a17de5c28cb3f4618bcfb8c3a65aa
ec961ed6b14ecf9c5a681a9cdc7b30ddddd4cff3094501931e117df7b643c90c
```
