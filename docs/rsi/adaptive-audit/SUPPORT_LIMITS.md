# What the recorded decisions can distinguish

This additional diagnostic was specified during collection, before assigning the expanded sample, generating revisions or evaluating a draft. It reuses the idea of [counting choices](../journal-results/DISTINGUISHABILITY.md) and applies it to decisions over newly generated scoring functions. It neither selects programs nor changes any [primary comparison](ANALYSIS.md).

## From a revision to a measured difference

Use the verified actions from all 12 writers. For a given journal, the unknown mean reciprocal rank of a ranking function lies between 1/12 and 1. Combine identical polynomials after dividing the integer coefficients by their positive greatest common divisor. A positive multiple yields the same ranks, including ties. Different normalized functions can still rank every observed title identically.

For a controller comparing common options, count how many times it selects each of the six fixed methods in five decisions. For an active program, count the ranking function in control at the requested revision five times. A fixed method also has count five. Map every choice to its normalized polynomial. Add the count vectors with the signed weights of a prespecified difference. Use the same mapping across generations, writers and assignments.

For a writer and journal, let c(r) be the signed count for function r. The counts sum to zero. The unknown difference is the sum of c(r) times the function's mean reciprocal rank, divided by five. Its absolute value is bounded by

```
U = (11/60) sum_r max(c(r), 0).
```

This follows by assigning rank one to every positive coefficient and rank twelve to every negative coefficient. A zero vector makes the measured difference exactly zero, even if two policies reach their choices through different actions. For a journal total, sum the signed counts across all writers first and then apply the same formula. This second bound captures cancellation across writers who use the same ranker. The comparison of tied audit scores is fully observed from choices and immediate evidence. Carry its exact signed value through the calculation.

## Consequences for interpretation

Use the pointwise upper values as inputs to the same 50,000 paired draws, omission checks and magnitude thresholds. All resampling weights are nonnegative. An upper value that fails an ordered lower limit cannot be made to pass that limit by any held scores. Require that the sharper journal totals permit the necessary mean and each journal deletion as well. The upper values do not need to be simultaneously attainable. Passing these checks establishes no evidence of improvement and provides no estimate of statistical power.

A second check enumerates all 4,096 subsets of the twelve writers. For each subset, count writer resamples containing none of its members. Even if all effects in the subset are positive, if the other writers contribute zero or less and at least 74 draws omit the subset, the value at index 73 cannot be positive. Report the range of counts for each subset size. This range describes the fixed random draws. The probability of missing a particular group of k writers in an independent draw is ((12 − k)/12)^12.

The [pre-outcome computation](decision_limits.py) reads the verified decisions, the submitted programs and the visible study information. It denies access to the held questions and all scoring outputs. Record the limits before opening held questions and repeat the computation in another process. After the [full analysis](outcome_analysis.py), the [comparison](check_limits.py) must reconcile all cell and journal differences, ordered estimates and omissions with their bounds. Preserve all comparisons, including a comparison that cannot pass. Distinguish such a limit of the recorded decisions from an observed loss, an uncertain positive estimate and a claim about how another agent might perform.

## Units

The serialized bounds use units of 1/60. The original analysis uses 1/1,663,200. Multiply by 27,720 to convert the bounds to the original integer scale. Journal entries are bounds on totals over twelve writers. For the audit-score comparison, both sets of entries store the exact signed differences. The audit-score comparison alone has no dependence on an unseen rank.
