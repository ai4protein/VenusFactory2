# Can later evidence tell a reviewer when to reverse an upgrade?

A reviewer tries to recover a paper's cited table from a masked Results paragraph. A new method uses word overlap with captions and column headers. The incumbent uses matching numeric strings in table cells. For a shared outlet, evidence from 2015 precedes the 2016 trial and a 2017 audit. Each window uses a different paper. The task concerns navigation in protein-related literature. It does not evaluate scientific correctness or experimental success.

The [screening protocol](PLAN.md) and source code were locked together before full-text retrieval. The [replay diagnostic](DIAGNOSTIC.md) was specified separately before the corresponding outcomes were seen. The [historical integration check](HISTORY.md) uses a prior exposed panel of 78 journals and a different objective. That panel cannot supply missing independent observations for this screen.

## Development decision

**Do not advance this design to a model comparison.** Of 128 outlets, 18 provided three eligible papers. Only three distinguished the two methods in both scored windows. No such outlet remained when a comparison required unique maxima for both methods at both stages. After a forced trial that caption retrieval lost, there was no observed benefit from restoring numeric retrieval at W2 under the specified tie rule. Both kinds of rollback errors cannot be estimated reliably here.

## Flow of papers

The initial search reported 12,195, 13,759 and 15,150 records by year. The first 500-record pagination implementation ended in a KeyError after 87 successful HTTP requests. The exact missing key was not logged. Three inspection requests checked the first pages. A revised reader used pages of 1,000, logged returned counts and handled cursor termination. The two frame passes then returned all 41,104 records with matching membership digests. Among 155 unambiguous journal pairs with at least six candidates in each year, 128 were selected in hash order.

Of the 128, 55 lacked an eligible first paper, 42 more lacked the second and 13 more lacked the third. This left 18 outlets in 18 components by the observed author keys. Actual author independence remains uncertain. The final analysis uses 54 papers including the 18 initial observations. **All 54 used the split-prefix mask** in which the table designator was outside the reference. This concentration in a single markup pattern limits transfer to other publishing styles.

| First applicable outcome | Documents |
|---|---:|
| Article type | 11 |
| License link | 135 |
| Missing usable author key | 389 |
| Table count | 234 |
| Table format | 31 |
| No eligible paragraph | 110 |
| Eligible at the article step | 122 |
| Total retrieved | 1,032 |

Of 122 article-level successes, 68 belonged to incomplete series. The primary retrieval made 1,109 XML attempts including 77 HTTP 500 responses. All 1,032 distinct requested documents were obtained. The loss audit recorded two additional HTTP 500 responses. The 18 first-year author exclusions in its fixed prefix all matched their original XML digests. Each had direct contributors but none explicitly typed as an author under the parser. This is a metadata limitation. The audit gives no evidence about what the missing observations would have scored.

Across the count probe, all frame passes, inspection, retrieval and secondary audit there were 1,351 HTTP attempts. The first ledger draft grouped an earlier phase under a shared string prefix. Separating the second frame label corrected the phase totals without changing a source or score. No new language model requests or tokens were used for these screens or the numerical replay.

## Accuracy and opportunities

Each entry gives correct first choices among 18 outlets after deterministic tie breaking. Parentheses give the number with multiple candidates at the maximum score.

| Method | W0 | W1 | W2 |
|---|---:|---:|---:|
| Caption and header | 15 (1) | 14 (0) | 17 (0) |
| Numeric overlap | 11 (3) | 12 (8) | 12 (4) |
| Combined | 12 (0) | 17 (1) | 15 (0) |
| All table words | 14 (0) | 15 (0) | 15 (0) |
| First in order | 8 (0) | 5 (0) | 9 (0) |
| Third or last available | 6 (0) | 4 (0) | 7 (0) |
| Expected uniform draw | 6.52 | 6.10 | 6.73 |

Numeric retrieval had eight tied maxima at W1. Awarding equal fractional credit to all top-ranked tables changes its W1 score from 12 to 13.37 and its W2 score from 12 to 12.67. A tie in the following table means equal correctness of the two retrieval methods on an outlet. It is distinct from multiple top-ranked candidates within either method.

| W1 outcome | W2 numeric win | W2 tied | W2 caption win |
|---|---:|---:|---:|
| Numeric win | 0 | 2 | 1 |
| Tied | 0 | 8 | 2 |
| Caption win | 0 | 3 | 2 |

The trial winner persisted twice and reversed once. Keeping the caption method after every forced trial and restoring numeric retrieval after a W1 loss differed in W2 score at just one outlet. Restoring hurt there. Uniform tie credit gave three persistences and one reversal. The unique-maximum sensitivity codes an ambiguous window as zero contrast and retains all outlets in the table. Zero in this diagnostic can therefore mean either equal correctness or an uninformative comparison. Both methods had unique maxima for 10 outlets at W1 and 14 at W2. Seven had unique maxima at both stages. Only two W1 and three W2 comparisons had nonzero differences and the sets were disjoint. Four outlets had at least three tables in each year. Both scored windows tied on all four. Excluding papers with incomplete author names removed no complete outlet.

## Exploratory rule replay

The prespecified 14-component minimum for a software diagnostic was met. The stricter screening criteria for an independent study failed. Across seven development rotations, each outlet was held out once at each generation. Training and approval data recur across rotations. All four arms yielded the same accuracy trajectories, including both rotated controls and independent training of admission alone.

| Score | G0 | G1 | G2 | G3 |
|---|---:|---:|---:|---:|
| Submitted rule, out of 36 | 28 | 27 | 27 | 26 |
| Approved rule, out of 36 | 28 | 25 | 28 | 29 |
| Forced trial, W2 only, out of 18 | 16 | 16 | 16 | 16 |

Always using caption retrieval scored 31 of 36. Always using numeric retrieval scored 24. The rotated control changed the audit outcome in six of 18 rows and the conditional totals in only three of seven blocks. Aligned and rotated joint learning generated different submissions in six of seven final rotations. The active rules differed in one. Identical total accuracy does not imply equivalent programs. Both the old and expanded rule inputs allowed the same in-sample lookup ceiling of five extra W2 answers relative to numeric. The endpoint gain of one answer over G0 cannot be attributed to feedback alignment, retention learning or additional inputs.

## Decisions and reproducibility

[Signed review](../../../src/agent/scientist/evidence_lab/signed_review.py) is an offline rule learner. It keeps immutable training rows and submits a bounded rule before a fresh review. It uses the observed advantage of retaining versus restoring at each pair of initial and trial signs. The new admission decision values the trial under the proposed retention rule. Zero estimated advantage preserves the parent's vote. The initial signs discard the difference between a tie with two hits and one with two misses.

The [replay engine](../../../src/agent/scientist/evidence_lab/offline_replay.py) previously compressed the initial pair and trial delta into a common mean and a spread. With empty within-case history, three cases shared the same features. A challenger win then a loss, a loss then a win, and an initial tie with both correct then a trial tie each gave normalized mean zero and spread one. Two additional inputs are available only to retention expressions. Separating the prefix mean and trial difference distinguishes all twelve combinations of two initial binary results and three signed trial differences in the language. The fitted sign table uses nine cells by design. This representational change does not establish an accuracy gain. The [supervisor](../../../src/agent/scientist/evidence_lab/paired_review.py) handles nominations, approval and reversals. No service default or production policy was changed.

Use an LF checkout and Python 3.12 or later with the standard library. From this directory run

```sh
python -B -E -S -W error -m unittest discover
python -B -E -S -W error verify.py
```

[Verification](verify.py) reads the [numerical observations](observations.json), the published [prior counts](../section-review/decisions/study.json), [acquisition ledger](resources.json) and [loss audit](losses.json). It checks the [manifest](manifest.json) and recomputes [support and diagnostics](analysis.json), [historical results](historical.json) and [approval counts](approvals.json). Computation is offline. The archive does not contain the authors, article identifiers, XML, prompts or model responses. It supports numerical replay, without independently authenticating the source markup or model provenance.

For an optional fresh acquisition, copy PLAN.md, source.py, links.py, campaign.py and support.py with LF endings to a new empty folder. Run source.py to check the retrieval digest. Only for the matching frame, run

```sh
python -B -E -S -W error campaign.py 7bbd219a959dc1103ff115b6939ffd99b9d4d544cdbf81e878fbf0209397cb2e 38186ccbcb216ddcc2b68154c9eb98b2a65a52a7ff7d698bd82e62364a5f6f48
```

This makes requests to Europe PMC, repeats the frame check and creates a one-use lock before attempting XML. A changed source may prevent exact reconstruction. Never overwrite the original run. Local traces keep all attempts, including unsuccessful ones. The public ledger identifies failed positions and retry numbers without recording article addresses. The secondary [markup check](attrition.py) took only W0 losses attributed to author parsing among the first 16 outlets, required matching XML digests and did not rescore any papers.
