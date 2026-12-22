# How do changes to Scientist transfer to later biomedical literature?

See the [precommitted design](REVIEW_RQ34.md) for the estimands, cohort, policy and decision rules. The [Europe PMC REST service](https://europepmc.org/RestfulWebService) supplied publication metadata. The target is the indexed publication type Review. Records with a different indexed type can also synthesize evidence, and [publication types in PubMed](https://pubmed.ncbi.nlm.nih.gov/help/#publication-types) may be incomplete. The retrospective evaluation tests an offline learner, with a separate training history for each held-out field.

## Replay

Use the frozen records file from the study archive for an exact run. The reference environment is Windows, CPython 3.14.3, NumPy 2.5.5 and single-threaded OpenBLAS. From the source root with Scientist dependencies installed, choose fresh output directories.

```bash
export PYTHONPATH=src OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONHASHSEED=0
python scripts/rsi/run_autonomous_research.py review-study seal dataset fresh-ledger
python scripts/rsi/run_autonomous_research.py review-study score dataset fresh-ledger "$KEY" fresh-score
```

Use the digest printed by the first command as `KEY`. For an exact replication compare it with the [published receipt](review_rq34/receipt.json) before scoring. The second command verifies the receipt, regenerates all trajectories under masking, compares bytes and evaluates that fresh replay. Another numerical runtime can produce different least-significant digits. The study archive also contains a standalone arithmetic audit, runnable with `python audit.py dataset ledger score` using the archived predictions.

To rebuild the frozen input from its archived page extracts run `python -m agent.scientist.review_study.collect pages rebuilt`. An empty pages directory starts a fresh retrieval from the public index. The collection code stores only derived title features, identifiers, publication flags and page provenance. A later query can return a different cohort. The registered scorer refuses a changed file.

## Strategy updates

Each local fit supplies a regularized logistic score. A five-dimensional continuous change modifies its intercept and temperature and blends logit differences from three alternative local fits. For each paired search the learner explores four of eight proposals. The initial selector maximizes calibration gain. In each round it fits a regression from calibration gain, variation across journals and proposal size to later gains, using its accumulated sufficient statistics. A reward-weighted update adjusts proposal locations and scales. A larger fraction of failed probes increases the weight on diversity. The decision controller estimates bias and uncertainty separately. Its observations include the paired audit of every refused or reversed proposal.

The archive contains the source and recipient search records, all generated proposals, the individual paired losses, provisional and final decisions, restored policies and counterfactual predictions. For each search arm and rotation seed the source phase evaluates 120 calibration, 40 learning, 16 gate and 16 audit program–block pairs. Recipient scoring uses the initial policy and four proposed policies with one fixed random tape. The same deployed parent remains active after either rejection or rollback.

## Findings

Of 26,791 retrieved entries, 56 lacked required metadata and 172 were duplicates. The 11,643 later papers cover 2,799 domain–journal groups. The 72 search trajectories comprise 24 seeds for each held-out domain. Lower Brier losses indicate more accurate probabilities.

| Adaptive policy | G0 | G1 | G2 | G3 | G4 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Protein engineering | 0.181351 | 0.181849 | 0.182662 | 0.182779 | 0.183267 |
| Medical imaging | 0.159200 | 0.159200 | 0.159200 | 0.159200 | 0.159017 |
| Cardiac rehabilitation | 0.097002 | 0.097079 | 0.097065 | 0.097098 | 0.097575 |
| Equal-domain mean | 0.145851 | 0.146043 | 0.146309 | 0.146359 | 0.146620 |

All four consecutive gain estimates were negative. All ten adjusted intervals included zero. The evidence supports neither sustained improvements in the update policy nor a reliable advantage for learned acceptance and reversal. The intervals also permit a small benefit. The focal corpus had the largest observed loss increase. Screening the top fifth of each year's protein engineering papers retrieved 49.75% of indexed reviews with adaptive G4, 49.80% with frozen and 50.00% with the base classifier, pooling review counts over years and seeds.

| Contrast | Estimate | Adjusted lower | Adjusted upper |
| --- | ---: | ---: | ---: |
| G1 minus G0 gain | −0.00019187 | −0.00092193 | 0.00008911 |
| G2 minus G1 gain | −0.00026633 | −0.00151412 | 0.00021204 |
| G3 minus G2 gain | −0.00004952 | −0.00034759 | 0.00016557 |
| G4 minus G3 gain | −0.00026084 | −0.00168749 | 0.00067374 |
| G4 minus G0 gain | −0.00076856 | −0.00260987 | 0.00052410 |
| Always minus adaptive loss | −0.00038297 | −0.00235168 | 0.00121026 |
| Veto minus adaptive loss | 0.00001066 | −0.00000069 | 0.00006563 |
| Static minus adaptive loss | −0.00026728 | −0.00118599 | 0.00052524 |
| Base minus adaptive loss | −0.00021239 | −0.00235855 | 0.00156475 |
| Unseen minus seen gain | 0.00024473 | −0.00105239 | 0.00166818 |

### Decisions under transfer

For each decision we compared the proposed child with the previous incumbent on the same later recipient papers. Accepting a better child or retaining the incumbent against a worse child counts as helpful. These repeated comparisons describe consequences at one step. They cannot identify the effect of an entire alternative trajectory.

| Adaptive action | Helpful | Harmful | Tied | Total |
| --- | ---: | ---: | ---: | ---: |
| Accept | 10 | 16 | 11 | 37 |
| Reject | 70 | 53 | 125 | 248 |
| Roll back | 0 | 1 | 2 | 3 |

The source gate permitted 40 provisional upgrades. Of the three reversed after audit, two tied on the recipient and one would have helped in imaging. In protein engineering, four of twelve accepted changes helped, four hurt and four tied. Rejection avoided 18 harmful changes while foregoing 16 beneficial ones, with 49 ties. The sole rollback tied. Across all five arms, 8,191 of 11,520 learning probes failed to improve on their local baseline. The archive retains all probes, including repeats across arms.

Three reversals provide little evidence about rollback precision. A large fraction of strategy changes produced indistinguishable recipient predictions by the primary measure. Performance on paired source journals alone did not reliably indicate the direction of transfer. The next independent evaluation should distinguish the probability that an upgrade changes a decision from its utility conditional on changing a decision. These cohorts have already been scored.
