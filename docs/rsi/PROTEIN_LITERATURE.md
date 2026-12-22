# Learning which changes transfer to protein literature screening

The [protocol](PROTEIN_LITERATURE_PLAN.md) designated protein engineering as the primary cohort before scoring. The [receipt](PROTEIN_LITERATURE_RECEIPT.json) records the two sets of sealed predictions. The 2025 records came from [Europe PMC](https://europepmc.org/RestfulWebService). The review indicator describes publication indexing. It provides no direct assessment of experimental protein engineering or of the scientific quality of individual reviews.

## Later citations

The controller learned from the [earlier study](REVIEW_STUDY.md). Of 1,440 historical decisions, 273 distinct comparisons remained after removing unchanged applications and collapsing duplicate comparisons across arms. These included 157 detrimental changes. There were 73 comparisons in protein engineering, 27 in medical imaging and 173 in cardiac rehabilitation. The resulting forecasts were fixed throughout the new evaluation. Within each trajectory Scientist continued to update its proposals, exploration, selection and running estimates of source optimism.

Screening probabilities improved on average between G0 and G4 in each topic. In protein engineering, the mean Brier loss fell from 0.183119 to 0.180976. Eight of 24 search seeds improved, one deteriorated and fifteen were unchanged. For a screening budget of 125 of 622 publications, mean recall among 174 indexed reviews was 51.15% with the learned controller and 50.89% with the frozen policy. The recall difference is descriptive.

| Topic | G0 | G1 | G2 | G3 | G4 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Protein engineering | 0.183119 | 0.182308 | 0.181371 | 0.181232 | 0.180976 |
| Protein folding | 0.169706 | 0.169014 | 0.168136 | 0.168054 | 0.167831 |
| Protein structure | 0.117484 | 0.116905 | 0.116395 | 0.116340 | 0.116226 |

The adjusted interval for cumulative improvement excluded zero. Each adjacent interval included zero, so the prespecified criterion for sustained improvement was unmet. At G4 the learned controller outperformed the previous adaptive controller. Its contrasts against unconditional acceptance and a static rule remained inconclusive. Disabling reversal produced identical predictions. The joint decision criterion was unmet.

| Contrast | Estimate | Adjusted lower | Adjusted upper |
| --- | ---: | ---: | ---: |
| G1 minus G0 gain | 0.00081146 | −0.00011670 | 0.00270495 |
| G2 minus G1 gain | 0.00093738 | 0 | 0.00376511 |
| G3 minus G2 gain | 0.00013826 | −0.00006743 | 0.00062653 |
| G4 minus G3 gain | 0.00025617 | −0.00002570 | 0.00115671 |
| G4 minus G0 gain | 0.00214328 | 0.00015829 | 0.00551132 |
| Legacy minus transfer loss | 0.00214567 | 0.00018221 | 0.00557887 |
| Always minus transfer loss | 0.00140585 | −0.00006158 | 0.00461997 |
| Static minus transfer loss | 0.00126970 | −0.00012020 | 0.00420607 |
| Veto minus transfer loss | 0 | 0 | 0 |
| Protein folding, G4 gain | 0.00187481 | 0.00004900 | 0.00500937 |
| Protein structure, G4 gain | 0.00125786 | 0.00001742 | 0.00351183 |

The eleven intervals use the same multiplicity correction. Uncertainty is conditional on the three topics and the historical training data. The comparison with the earlier controller includes the benefit of additional historical labels. It cannot isolate the contribution of the decision rule from the information available to train it.

## Decision outcomes

Of 96 proposed changes, 65 selected the same local screening program as the incumbent. Of the 31 that changed the program, the controller accepted 11. Ten improved the primary outcome and one worsened it. Each of the other 20 changes would have increased loss. No acceptance was reversed, so the data cannot establish the value of rollback. Among the same proposals, three had opposite effects across topics. The three topic outcomes share the same search history.

An exploratory check identified one harmful acceptance on the primary cohort. At seed 38 in the first round, the initial and revised forecasts were both positive despite a negative source audit. The accepted change increased recipient loss by 0.000041. Across the six search arms, 3,316 of 4,608 learning probes failed to improve on the local baseline. All proposals and their outcomes remain in the archived ledgers. The current cohorts have now been evaluated.

## Reproduction

From the repository root, use the archived input directory with the four pinned files. Set `OPENBLAS_NUM_THREADS=1` and `OMP_NUM_THREADS=1`. Choose fresh output directories.

```bash
python scripts/rsi/run_autonomous_research.py protein-literature seal input ledger
python scripts/rsi/run_autonomous_research.py protein-literature score input ledger "$KEY" score
```

Use the digest returned by the first command as `KEY`. Scoring verifies the code and ledger, replays the experiment with masked labels, and requires the same digest before evaluation. The stand-alone module is `agent.scientist.protein_literature` on `PYTHONPATH=src`. The original inputs are required because later index updates can change the article roster. The independent audit accepts the archived records and sealed predictions without fitting models. Linux and Windows agreed on all 576 unique decisions and 720 application choices. Maximum probability discrepancy was approximately 1.0 × 10⁻¹².
