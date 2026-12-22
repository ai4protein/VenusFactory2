# Can Scientist learn when to reverse a change in its literature screening strategy?

## Locked design for RQ3 and RQ4

The task is to prioritize review literature using a title before looking up its publication type. Protein engineering is the focal corpus. Medical imaging and cardiac rehabilitation provide two transfer settings. This is a retrospective bibliographic study. It measures neither the correctness of a review's conclusions nor performance on experimental protein design. The policy learner runs inside offline Scientist with a fixed interpreter. No language model is trained or prompted.

### Cohort and chronology

Query [Europe PMC](https://europepmc.org/RestfulWebService) for each exact phrase in TITLE_ABS with SRC:MED and PUB_YEAR:[2000 TO 2024]. The response is one if the semicolon-delimited publication types contain the case-insensitive token `review`. Other known types score zero. Database indexing can change. Remove missing title, PMID, journal, year or type. Retain the earliest eligible record for shared PMID, DOI or normalized title, breaking ties in the listed domain order then lexical PMID. Use only title length, typography and twelve sets of generic rhetorical cues for prediction. Journal name hashes define clusters. No citation counts, authors, article text, publication type, or year enter the features.

Fit on 2000–2009 and calibrate on 2010–2011. For generations 1 through 4 learn on 2012, 2014, 2016 and 2018 respectively. In the year after each learning block sort journals by SHA-256 of `review-v4/{domain}/{year}/{journal}`. Use the first floor(half) for an upgrade decision and the remainder for an audit. The 2020–2024 cohort is always withheld. Distinguish journals present in the fit period from those absent. The latter may occur in calibration. The design is a time split by publication year using one modern index snapshot, with no assumption of historical index availability.

For each of three rotations learn on the two other domains, using no outcomes from the recipient. Transfer only the update policy. For each checkpoint use identical local fit and calibration data and the same random tape in the recipient. Start afresh from the same regularized logistic classifier. Use 24 search seeds (0–23), paired across checkpoints and controls. Each seed uses an independent trajectory per rotation. A seed is a computational replicate.

### What changes

Each policy generates eight continuous changes to the log odds of review status. These can alter the intercept and temperature or move toward strongly regularized, rhetorical-only or typography-only fits. Explore four of these with a trade-off between centrality and diversity, then select by predicted gain on future records, with the baseline available. Each generation uses the calibration and subsequent learning losses of all four probes on both sources to update the distribution, exploration and prediction of future gain. Persist program parameters, probe choices, failures, controller statistics, decisions and candidate histories. No hand selection of upgrades. No change to the stopping rule on seeing a result.

Give all five search arms identical logical budgets including discarded proposals and shadow evaluations. On separate paired tapes compare both parent and child on each source. Use the average of the two journal-mean loss differences (parent minus child), with the standard error of the mean computed from independent within-source journal variances. Make the provisional decision before accessing the audit. The audit uses the same programs on separate journals. A rollback restores the entire incumbent search policy. The decision maker retains the gate and audit pair for every proposal, including rejections.

- Frozen keeps the initial policy. Always accepts all proposals.
- Static accepts positive gate gains and rolls back on negative audit gains.
- Adaptive estimates optimism and dispersion from past gate-minus-audit errors augmented by one zero. Subtract mean optimism from gate gain to obtain F. Combine gate standard error and population dispersion scaled by sqrt(1+1/n) in quadrature to obtain U, where n includes the zero. Accept provisionally when F exceeds U. Given audit gain A and its standard error S, weight the audit by w = (2U²+S²)/(3(U²+S²)), or 1/2 if both vanish. Roll back when A and (1−w)F+wA are both negative.
- Veto uses adaptive acceptance with rollback disabled. Base retains the original local logistic classifier.

Round decision margins to ten decimals. Retain the parent on an acceptance tie. Keep the starting classifier on a zero selection margin. Break other ties by stable index. Seal probabilities for all deployed checkpoints and every proposed child, including rejected or reversed changes, on the same recipient tape. Publish the receipt before scoring. Require an exact blind replay. Fail closed on missing or nonfinite predictions, altered records or code. Keep failed attempts. Report mechanical acceptance separately from scientific findings.

### Estimands

Use Brier loss averaged first within journal, then equally over journals and seeds within each domain, then equally over domains. G(g) is frozen minus adaptive loss at generation g. The primary RQ3 test requires positive lower bounds and nonzero widths (both above 1e−12) on each of the four consecutive changes in G and the total G4 minus G0 change. This tests whether the policy delivers progressively larger gains from identical local starts.

For RQ4 compare G4 losses of always, veto and static minus adaptive. Require all three lower bounds and widths above 1e−12 for aggregate governance superiority. Also compare base minus adaptive and G(4) in unseen minus seen journals. Use all ten contrasts in one family. Report the focal corpus separately. Count acceptances, rejections and reversals by the direction of each child's realized recipient gain relative to its previous incumbent, rounded to ten decimals. Counts are descriptive and correlated. A tie signals identical mean performance to that precision. As secondary descriptive outcomes report recall of indexed reviews in the top 20% of each year's papers (round up, ties by lexical PMID) and deterioration by domain and journal exposure.

Use 50,000 paired crossed bootstrap draws. Per domain in order protein, imaging, rehab, use 100 batches of 500 draws on a common PCG64 stream seeded 20261222. Draw 24 seed positions with replacement then resample sorted seen and unseen journals separately with replacement, preserving stratum sizes, crossing selected seeds with selected journals. Share weights across versions. Use linear percentile limits 0.0025 and 0.9975 for nominal 95% family coverage. This estimates conditional uncertainty on three fixed corpora, splits and fits. It excludes uncertainty from topic selection, correlated journals across corpora, and index revisions.

### Snapshot


Records SHA-256 `485c501801c0491f49a67adae0670c82a59309b1350f5343f40d3671462cdb2b`

| Phrase | Eligible | Fit | Calibration | History | Test | Seen / unseen test journals |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| protein engineering | 5793 | 1175 | 317 | 2184 | 2117 | 145 / 346 |
| medical imaging | 12954 | 1749 | 694 | 4084 | 6427 | 285 / 1311 |
| cardiac rehabilitation | 7816 | 1484 | 443 | 2790 | 3099 | 165 / 547 |

The public metadata snapshot includes type flags. During collection, example responses were inspected for API schema. No checkpoint has been evaluated on the test cohort. The blind adapter masks test flags before model fitting and simulation. This is procedural separation, without a third-party custodian.
