# How much could a sign-based admission rule improve?

This post hoc analysis separates the performance of the starting rule, the
empirical minimum in a restricted class, and the gains actually realized by
the recorded trajectories. It uses the original ranking anchor and challenger
menu. The estimand is regret on common comparisons. It does not measure the
quality of the ranking retained by an agent or the accuracy of any one
decision about a proposed rule change.

## Comparisons and units

Each of the 50 external triples supplies six assignments of the three
families to the roles of initial gain, audit gain and delayed gain. Each
assignment supplies 15 comparisons against the anchor. All 4,500 comparisons
receive equal weight. Their reuse of families and challengers precludes
treating them as independent trials. The analysis repeats the calculation
using graded and strict relevance credit. Each calculation uses the same
triple order as the original evaluation.

Let \(x,y,z\) denote the three signed gains in basis points. Accepting a
challenger costs \(\max(-z,0)\). Retaining the parent, whether by immediate
rejection or rollback, costs \(\max(z,0)\). Mean regret is reported in
percentage points, dividing basis points by 100. A positive
`gain_vs_g0_pp` means a reduction in regret relative to G0. The G0 rule
accepts exactly when \(x+y>0\).

Within each of the nine pairs of signs of \(x,y\), the table reports counts,
the fractions of positive and negative \(z\), mean \(z\), total beneficial
mass \(B=\sum\max(z,0)\), and total harmful mass
\(H=\sum\max(-z,0)\). Both masses are nonnegative sums in basis points.
Fractions include zeros in their denominators. Empty cells have zero mass,
with undefined fractions and means represented by JSON null.

## What each comparison establishes

* `retain_all` and `accept_all` give the costs of the two constant actions.
* `posthoc_fixed` uses external outcomes to pick one constant action per cell.
  Acceptance costs \(H\) and retention costs \(B\), so the minimizing action
  accepts when \(B>H\) and retains on ties. Summing \(\min(B,H)\) over cells
  gives the exact minimum total loss among the 512 fixed binary mappings.
  This minimum applies only to that class on these observations. G0 can vary
  its decision within cells with opposite signs, and may achieve lower regret
  than the best fixed map. A negative difference from G0 is therefore possible.
* `leave_one_triple_out` removes all 90 comparisons from one triple at once.
  It learns the sign map on the other 49 RELISH triples, then scores the
  withheld triple. A zero net gain or an unseen cell invokes G0. This fallback
  can use signal magnitudes. Fold mappings and regrets follow the order of
  `triples` in the corresponding section of `results.json`. This diagnostic
  uses external labels from other triples and overlapping training folds. It
  cannot establish performance under deployment without target labels.
* `historical_direct` fits one rule per chain using the same 510 historical
  development families, grouped into 170 triples per chain. The 60 calibration
  families used to select the anchor stay out of these maps. Each fit uses
  all historical blocks and the same tie fallback as the leave-one analysis.
  Each rule is applied directly to all external triples, bypassing admission.
  The report gives individual mappings and regrets plus the equally weighted
  six-chain mean. The chains reuse the same families in different groupings.
* `realized_g5` reproduces each original arm's mean G5 regret and G0 to G5
  reduction from the verified evaluation. The empirical arm in that evaluation
  makes sequential proposals subject to admission. Direct historical fitting
  instead uses the full development history in a single fit.

These analyses were added after evaluation. Neither external fitting procedure
is an independent deployment comparison. Differences involving the diagnostic
rules do not constitute equal-budget primary endpoints, estimates of the
causal effect of admission, or bounds on a broader class of rules.

## Offline reproduction

From the repository root, run the following commands after sealing and
evaluating both the original and paired continuation studies.

```sh
python -B -S -m scripts.evidence_lab.memory_capacity --write
python -B -S -m scripts.evidence_lab.memory_capacity
```

The program checks both receipt seals, the evaluated transfer digest, and the
independent archive audit before fitting the diagnostic rules. It checks the
triple order and G0 regret against the evaluated trajectories. The first
command creates `capacity.json` if absent. Both commands compare the saved
diagnostics with the recomputation. Neither issues model requests or changes
an existing archive.
