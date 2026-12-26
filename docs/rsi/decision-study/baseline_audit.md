# Fixed alternatives to the learned admission rule

This **post hoc analysis** compares three simple choices on the same proposals as the [decision study](results.md). The independent transfer sample left no room to improve on keeping the parent. In the supplementary challenge, keeping the parent gave lower mean regret than any of the five rule versions. Requiring positive evidence at both stages gave higher regret than any version. The conclusion therefore depends on the comparator.

## Paired comparisons

For each recorded decision, **keep** retains the parent and **replace** accepts the proposal. **Both positive** accepts only when the gate and audit gains each exceed the study's numerical floor of 10⁻¹². It ignores the parent's threshold, earlier errors and standard errors. Rejection and rollback both keep the parent. We held subsequent proposals and training histories fixed. These comparisons measure one decision at a time. They do not estimate where alternative searches would have ended.

Regret is the loss relative to choosing the better of the two procedures on the follow-up cohort. For a parent-minus-proposal loss difference *d* and acceptance indicator *a*, regret is max(0, *d*) − *ad*. Smaller values are better. All losses and differences below are in millionths of Brier loss. Each difference subtracts observed regret from comparator regret, so positive values favour the observed rule. Parentheses give paired standard errors clustered by journal.

| Sample and rule | Decisions | Observed | Keep | Replace | Both positive | Keep − observed | Both positive − observed |
|---|---:|---:|---:|---:|---:|---:|---:|
| Live learning path | 48 | 567.89 | 368.07 | 618.85 | 561.31 | −199.83 (154.56) | −6.59 (16.70) |
| Live frozen path | 48 | 488.44 | 413.40 | 550.13 | 511.80 | −75.03 (167.38) | +23.36 (77.64) |
| Transfer, each of G0–G4 | 36 | 0.00 | 0.00 | 1,356.35 | 0.00 | 0.00 (0.00) | 0.00 (0.00) |
| Challenge G0 | 144 | 901.75 | 628.81 | 628.81 | 967.56 | −272.94 (112.63) | +65.81 (41.94) |
| Challenge G1 | 144 | 853.19 | 628.81 | 628.81 | 967.56 | −224.38 (102.04) | +114.37 (59.87) |
| Challenge G2 | 144 | 841.40 | 628.81 | 628.81 | 967.56 | −212.59 (104.13) | +126.15 (60.30) |
| Challenge G3 | 144 | 889.37 | 628.81 | 628.81 | 967.56 | −260.56 (114.34) | +78.19 (42.56) |
| Challenge G4 | 144 | 901.45 | 628.81 | 628.81 | 967.56 | −272.64 (112.56) | +66.11 (41.99) |

Each live path includes the same 12 initial decisions and 36 later decisions on its own proposals. The live comparison uses the 2015, 2018, 2021 and 2024 follow-up cohorts. It differs from comparing the two final procedures in 2025. Transfer and challenge both use 2025 outcomes. The transfer sample contains 12 proposals evaluated under three learners. All 12 were harmful. The transfer result gives no information about recovering a missed improvement.

The challenge includes both directions of each pair. Reversing a pair negates its gain, so keep and replace have identical mean regret by construction. Among 126 non-tied choices per checkpoint, either constant rule made 63 correct choices. The observed counts were 51, 53, 55, 54 and 51. All 144 decisions contribute to mean regret, including 18 ties. This comparison describes a deliberately balanced challenge. It cannot estimate how often replacement helps among naturally generated proposals.

## Dependence and sensitivity

Only three changes in retention account for the increase in regret from G2 to G3. All concern citations in panel F. Learner 1 accepted replacements 1→0 and 3→2, and learner 3 accepted 2→0. For each of the 300 articles, let *Lᵢ* denote loss under procedure *i*. Procedures 1 and 3 had exactly equal losses on every article. The summed gain therefore reduces to a single contrast.

> (*L₁* − *L₀*) + (*L₂* − *L₀*) + (*L₃* − *L₂*) = 2(*L₁* − *L₀*).

Dividing the mean of this sum by 144 gives a change of −47.96 (20.87) in the advantage of the learned rule. The three changes provide one contrast on the same articles. More generally, the 12 directions among four procedures in a task span at most three linearly independent loss differences. Repeating them under three learner states does not supply new articles.

| Challenge task omitted | Decisions | G2 vs keep | G3 vs G2 | G4 vs keep |
|---|---:|---:|---:|---:|
| None | 144 | −212.59 | −47.96 | −272.64 |
| E citations | 108 | −283.46 | −63.95 | −363.52 |
| E PDF | 108 | −302.61 | −63.95 | −366.96 |
| F citations | 108 | −155.15 | 0.00 | −170.87 |
| F PDF | 108 | −109.15 | −63.95 | −189.21 |

Omitting F citations eliminates the G2 to G3 decline. The disadvantage against keeping the parent at G2 and G4 persists after each omission. The corresponding difference on the live learning path ranges from −275.14 to −142.13 across omissions. Removing a task from scoring leaves all prior updates intact. The analysis cannot determine whether withholding that task's feedback would have improved future choices.

For each paired effect, repeated contributions were summed within article before centring journal totals by their share of all observations. The live comparisons cover 2,400 distinct follow-up articles in 1,062 journals. Each independent sample contains 600 distinct evaluation articles. The standard errors condition on the realized procedures, query panels and model responses. They omit variation across new tasks or independent runs. These exploratory comparisons have no adjustment for selecting a checkpoint or examining multiple alternatives.

The three samples have disjoint article identifiers. Exact matches to the primary sample's journal field were common. Among the 351 transfer journals, 272 also appeared in the primary sample through 2024, accounting for 507 of 600 transfer articles. For the challenge the corresponding figures were 253 of 368 journals and 471 of 600 articles. Including the primary 2025 cohort raises the article counts to 512 and 475. Shared journals limit claims about transfer to unseen publication settings. These counts alone do not indicate leakage of labels.

The [numerical audit](baseline_audit.json) includes all task omissions, paired standard errors and overlap counts. Each switch records panel, endpoint, parent, candidate, learner and the change in the acceptance indicator. From the repository root, run `python -B -m scripts.evidence_lab.audit_decision_baselines` to check the archived inputs, reconstruct the decisions and compare the results with the saved audit. The replay uses the Python standard library and makes no model requests.
