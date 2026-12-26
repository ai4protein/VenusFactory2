# Why the third review-indexing update lost ground

The third update increased 2025 Brier loss relative to the second in both archived review-indexing runs. The two runs reused the same articles. Each of the four paired differences was smaller than 1.3 journal-clustered standard errors. Both third-generation searches retained a lower point estimate of loss than the original founder in both samples.

## Paired loss changes

Values are gains in units of 10⁻⁶ Brier loss, with standard errors in parentheses. Positive values favour G3. Each comparison uses 300 articles. The repeat used the SSH connection and generated a separate sequence of proposals. In each sample both runs used identical evaluation records.

| Review-indexing run | 2025 sample | G2 loss minus G3 loss | Candidate partitions | Smoothing |
|---|---|---:|---:|---:|
| First | Original | −145 (259) | −61 (240) | −84 (88) |
| Repeat | Original | −247 (280) | −126 (217) | −121 (118) |
| First | External | −241 (235) | 0 (0) | −241 (235) |
| Repeat | External | −404 (327) | 0 (0) | −404 (327) |

Both updates increased the weight assigned to the overall training prevalence, from 8 to 12 and from 12 to 18 pseudo-observations. In the external sample, both generations selected the joint partition of query group and title length. Smoothing accounted for the entire difference there. In the original sample, G3 also split those strata by the presence of a question mark. Just two titles contained one. Their contributions to the partition term were −145 and −205 in the two runs, respectively, against +84 and +79 from the other 298 titles. These contributions use the full sample denominator. Estimates for such sparse strata warrant particular caution. The change in ranking penalty contributed zero. The length quantile and admission threshold were unchanged.

## Selection and sensitivity to individual journals

In the first run, G2 selected title length alone for the 2024 audit, whereas G3 selected the combination of query group, title length and a colon. The audit gain of +1,423 (5,880) changed sign on deleting either of two journals from the 194 scored journals. In the repeat, both searches chose the three-way partition. Its audit gain of +276 (299) remained positive under every single-journal deletion. In both runs, removing one journal at a time from the preceding calibration year never changed the winning partition at the gate, audit or either 2025 evaluation.

As a sensitivity analysis, we held each procedure’s 2024 winner fixed and refitted its rates using the appropriate 2025 training window. On the original sample, the resulting G3 gains were +17,847 (6,707) for the first run and −415 (260) for the repeat. In the first run, annual reselection reduced loss by 18,052 (5,703) for G2 and only 60 (2,168) for G3 relative to the respective fixed winners. The earlier advantage largely disappeared when G2 also selected a joint partition. A positive audit contrast therefore offers limited information about the next comparison when both procedures can change their selected predictor.

## Retrospective calibration of the decision rule

The [feedback study protocol](PROTOCOL.md) was developed after inspecting these examples. We applied its rule to the historical G3 proposals with their actual G2 parents held fixed. Both runs had two earlier positive gates followed by positive audits. The smoothed failure probability was therefore 1/4, giving a zero gate multiplier and an audit margin of half a standard error. Both proposals passed the gate. The first audit gain reached only 0.24 standard errors and depended on individual journals, so the rule would have rolled back that proposal. The repeat reached 0.92 standard errors and survived the deletion check, so the rule would have accepted it despite the subsequent loss increase. Both proposals were accepted historically. This retrospective comparison illustrates a remaining failure mode. Evaluation of the rule requires new samples.

## Open access

The third proposal failed the 2023 gate with a gain of −3,018 (1,795). Both rules retain G2. The zero adjacent change in active predictions follows directly from that decision. Relative to the founder, gains were +32 (88) on the original sample and −30 (39) on the external sample. In a separate replay of the rejected proposal, G2 and G3 both selected title length on the original sample. On the external sample G2 selected a colon indicator and the proposed G3 selected a constant, giving −214 (300) relative to G2. The evidence for an improvement in open-access prediction is inconclusive.

## Analysis

We refitted the original procedures on 2017–2023 and the external procedures on 2022–2023. Each used its own 2024 calibration records and 2025 test records. For each mixture of G2 and proposed G3 components we repeated the four-partition search against a constant. We allocated each article’s loss difference by averaging each component’s marginal contribution over all orders of substitution, the exact Shapley decomposition. Contributions sum to the paired change before rounding. Their standard errors account for clustering within journals and are conditional on the observed paths and fitted searches. They do not capture variation across new model draws.

Run `python -B -m scripts.evidence_lab.decompose_g3` from the repository root to reproduce [the contrasts](diagnosis.csv) and [the full substitutions, selection scores and sensitivity checks](diagnosis.json). The gain columns compare the proposal with G2. The active gain columns apply the historical decision. Historical records and subsequent policy choices remain fixed.
