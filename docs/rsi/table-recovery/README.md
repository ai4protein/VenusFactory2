# When should a reviewer adopt only part of a revision?

The [earlier study](../section-review/decisions/README.md) found that changes to admission helped on the observed sample while changes to retention harmed performance. Here we added an offline decision method that can retain either part of a proposed rule. Applying it to cumulative evidence **did not improve the final result**. A check on a later batch recovered some lost performance, but its final score was matched by freezing retention at the outset. Both comparisons were designed after seeing the data.

## How Scientist reviews a change

[Paired review](../../../src/agent/scientist/evidence_lab/paired_review.py) evaluates four versions on the same completed cases. It compares the incumbent with changes to admission alone, retention alone, or both. The first function decides whether to try a proposal. The second decides whether to keep it after the trial. Each comparison includes the payoff of the full two-window choice. A separate comparison asks what would happen after forcing installation in every case, including those a given rule would refuse.

A change must raise mean utility across batches and win more batches than it loses. Ties abstain in the latter count. Changing retention must also improve the common forced comparison. Changing both functions requires beating each single change. The method prefers a smaller edit on a tie. These are selection rules. They do not test statistical significance.

For the native offline language, each unrelated offer starts from a fresh [State](../../../src/agent/scientist/evidence_lab/offline_replay.py). The review history is accumulated across completed batches. The within-offer state does not carry into other cases. This distinguishes learning across review batches from using earlier reports inside an offer. Admission and keep votes are fixed before their respective outcomes. A rejected offer remains scored in the forced comparison. Positive keep retains. The older numerical archive instead encoded positive restoration, so zero in that archive must retain.

`Supervisor.advance` uses completed batches for retrospective calibration. `Supervisor.nominate` binds a proposed rule to a parent and declared development keys. `Pending.resolve` accepts a new validation batch only after nomination and before another decision. Declared training exclusions accumulate across nominations, including rejections and reversals. This checks supplied identities and times. It cannot verify data custody or prevent a caller from simulating another branch. A reversal of the last installed review function is considered first, on post-installation evidence alone. A simultaneous nomination stays in the trace and needs resubmission against the changed parent. Missing deliveries, rejections, revisions and reversions leave distinct records. The previous version is a one-step reference. These operations do not change the production policy.

## Historical replay

The [comparison design](COMPARISON.md) holds the published submissions fixed. The archive supplied three lineages and three opportunities per lineage. Writers did not generate new submissions after the simulated choices. The reassigned condition preserves the author's own archived submissions and uses the same outcome rotation in the approval step. See the cross below for the effect of separating these two changes.

The 78 journals contributed 312 scored papers. Three writers, three pairs and two initial orientations give 5,616 repeated scoring positions. A forced installation comparison scores only the last window, with a denominator of 2,808. The frozen starting rule scored 4,772 and 2,420 respectively. The previously reported simple cumulative count rule scored 4,779.

| Rule adoption | Linked G1 | Linked G2 | Linked G3 | Linked forced G3 | Reassigned G1 | Reassigned G2 | Reassigned G3 | Reassigned forced G3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| As submitted | 4758 | 4769 | 4769 | 2400 | 4763 | 4752 | 4738 | 2368 |
| Admission only | 4772 | 4783 | 4783 | 2420 | 4763 | 4781 | 4766 | 2420 |
| Retention only | 4761 | 4761 | 4761 | 2400 | 4772 | 4736 | 4736 | 2368 |
| Whole, latest batch | 4758 | 4769 | 4769 | 2400 | 4763 | 4752 | 4738 | 2368 |
| Whole, all batches | 4758 | 4758 | 4769 | 2400 | 4763 | 4763 | 4751 | 2388 |
| Separate, latest batch | 4758 | 4769 | 4769 | 2400 | 4763 | 4752 | 4738 | 2368 |
| Separate, all batches | 4758 | 4758 | 4769 | 2400 | 4763 | 4724 | 4741 | 2379 |

In the linked arm the G2 proposals improved on G1 in the second batch but lost in the first. The rule requiring more wins than losses deferred all three changes. All three authors returned the same functions again at G3. With a third batch available each of those proposals now had two wins. The final six functions matched automatic adoption exactly. A late rise in the score of the review system can therefore occur without the author having written any new function.

## A later batch for validation

The [delay analysis](DELAY.md) was added after the first replay. It uses the second development batch to judge G1, and the third to judge G2. No later batch was available to judge G3. Only the two archived opportunities with later observations enter this comparison. The branches incur different waiting times. Development journals may recur between batches.

| Review at two opportunities | Linked G1 | Linked G2 | Linked forced G2 | Reassigned G1 | Reassigned G2 | Reassigned forced G2 |
|---|---:|---:|---:|---:|---:|---:|
| As submitted or same-batch whole or separate | 4758 | 4769 | 2400 | 4763 | 4752 | 2368 |
| Admission only | 4772 | 4783 | 2420 | 4763 | 4781 | 2420 |
| Retention only | 4761 | 4761 | 2400 | 4772 | 4736 | 2368 |
| Whole, later | 4766 | 4769 | 2414 | 4772 | 4758 | 2400 |
| Separate, later | 4772 | 4783 | 2420 | 4772 | 4773 | 2420 |

The separate later review changed one linked admission function at the first opportunity and three at the second. It changed no retention functions. Freezing retention gave the same result. This sample cannot establish a benefit from learning how to retain or reverse a change. The empirical replay tests the component selection procedure. Reversing a previously installed *review rule* is exercised by synthetic histories only. Withdrawing a *document locator* is a different action measured on the historical comparisons.

## Which part of the comparison changes the result?

The [additional cross](crossed.py) reuses the same proposals when changing which evidence is available to the reviewer. The two words in each column denote the feedback pairing for the author and reviewer respectively. The immediate policies end at G3 and the later policies at G2.

| Review | Linked / linked | Linked / reassigned | Reassigned / linked | Reassigned / reassigned |
|---|---:|---:|---:|---:|
| Whole, latest | 4769 | 4769 | 4752 | 4738 |
| Separate, latest | 4769 | 4783 | 4766 | 4738 |
| Whole, history | 4769 | 4758 | 4750 | 4751 |
| Separate, history | 4769 | 4772 | 4765 | 4741 |
| Whole, later | 4769 | 4772 | 4766 | 4758 |
| Separate, later | 4783 | 4772 | 4780 | 4773 |

For a comparison at the same G2 horizon the four immediate policies give the following counts, in the same column order. Both later policies above already end at G2.

| Review at G2 | Linked / linked | Linked / reassigned | Reassigned / linked | Reassigned / reassigned |
|---|---:|---:|---:|---:|
| Whole, latest | 4769 | 4769 | 4752 | 4752 |
| Separate, latest | 4769 | 4783 | 4766 | 4752 |
| Whole, history | 4758 | 4758 | 4763 | 4763 |
| Separate, history | 4758 | 4772 | 4763 | 4724 |

For separate review over the full three-round history, correct pairing on the reviewer side changed the score by -3 points on linked submissions and +24 on reassigned submissions. The 28-point diagonal difference therefore cannot be attributed to better review. These are descriptive contrasts. The original test was already known, and the authors never received feedback from these alternative histories.

## Independent task feasibility

A separate [development plan](PLAN.md) asked whether a reviewer could locate an explicitly referenced table after masking the reference. The query targets English, openly licensed protein-related papers in 2011 with a mention of Table 3 in Results. The pointer is a [JATS cross-reference](https://jats.nlm.nih.gov/archiving/tag-library/1.3/element/xref.html). It does not establish that the table supports the statement. This is a new navigation task. There was no writer evaluation on the articles.

The [Europe PMC query](https://europepmc.org/doc/EBI_Europe_PMC_Web_Service_Reference.pdf) returned 1,872 records. We sampled 256 before scoring. All 256 XML responses were retrieved. The original parser excluded four by article type, 67 without the required explicit license link, 11 by candidate count and 44 by table format. A further 127 lacked three different eligible targets. Only three articles from three journals remained. The screen required at least 40 articles from eight journals, at least eight wins in each direction and 15 informative last windows. **It failed all five support criteria.** No article was substituted.

Among the 130 articles reaching paragraph extraction there were 35 eligible paragraphs referring to 32 distinct article-table combinations. Another 348 paragraphs were rejected by the residual designator detector. It can reject cases where the visible word Table remains outside an otherwise valid citation tag. The parser can count an embedded caption reference as if it belonged to the enclosing paragraph or admit a table with empty data cells. A [separate audit](AUDIT.md) applied stricter masking and cell checks to a second retrieval. All 256 response digests matched. The stricter check counted two empty-cell exclusions and retained 33 paragraphs pointing to 30 distinct targets. The three eligible documents and their anonymized scores were unchanged.

Of just six W1 and W2 questions, the caption and header rule answered four correctly and the number rule answered two. One caption maximum and four numeric maxima were tied before the hash tie breaker. The corresponding counts for equal weighting, all table words and the first table were three, five and two correct. The caption rule won on two articles, tied on one and lost on none. W1 and W2 each had one disagreement on correctness, on different articles. No article had a disagreement in both windows. Targets are distinct within each paper, so the association between repeated choices and success can be mechanical. These totals support no conclusion about the relative quality of retrievers or the benefit of updating a decision rule.

Acquisition recorded 277 attempts, 264 successful requests including search pages and 13 HTTP 500 responses. Rechecking recorded 274 attempts, 260 successes and 14 HTTP 500 responses. Each transient failure recovered. The first collection emitted resource cleanup warnings for HTTP errors. No raw text, article keys or journal identities enter the numerical archive. Its checks cannot independently authenticate the live source or reconstruct passages. The table study consumed no model tokens. The historical replay used the already recorded [27 requests](../section-review/decisions/resources.json) without additional model calls.

## Offline checks

Run in this directory with the archived directory structure and original LF endings, using a standard-library Python 3.12 or 3.14 interpreter.

```sh
python -B -E -S -W error -m unittest discover
python -B -E -S -W error verify.py
```

The final line should read `f9c9cc88eea30f57ef39437f44a11826d9154b7e56906872ba2330a5b9d70e60`. Verification checks both sampling summaries and recalculates the trajectory, delay and cross comparisons. The [original counts](screen.json) and [audit counts](sensitivity.json) are the only new empirical inputs in this directory. No network or account access is required. From the repository root run the native rule tests separately.

```sh
python -B -E -S -W error -c "import sys, unittest; sys.path[:0]=['src','tests/rsi']; unittest.main(module=None,argv=['test','test_offline_replay','test_paired_review'])"
```
