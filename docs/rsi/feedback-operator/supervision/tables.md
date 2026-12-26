# Decisions about proposed replacements for the learner

**The joint criterion for sustained transfer was not met.**

This secondary replay evaluates a fixed proposal bank. Each of 12 paths contributes nine offers on every test triple. Missing proposals receive the parent's scores. The two corpora share proposals and histories. The comparison cannot establish how an alternative supervisor would change subsequent proposals or descendants.

## Shared proposal delivery

Treatment | Delivered | Missing | Scheduled
--- | --- | --- | ---
Paired | 60 | 0 | 60
Mixed | 60 | 0 | 60
Pooled | 60 | 0 | 60

## Reading the tables

Regret is expressed in percentage points (pp) per period. Lower regret is better. Alignment advantage is regret under the full shuffle minus aligned regret. The first eleven savings subtract aligned G5 regret from comparator regret. The last two measure growth in alignment advantage. Positive estimates favor aligned G5.

The analysis weights paths and disjoint triples equally. Intervals add and subtract four times the root sum of squared marginal standard errors (SE). These approximate intervals condition on the same fitted rules and calibration sample. Deletion ranges show the smallest and largest estimates after removing one whole path or triple. The checks use unrounded estimates.

The tables recompute contrasts, margins, deletion ranges and thresholds from stored losses, and count realized actions and switches from decision strings. Delivery, sign support and outcome-specific counts come from the archived audits and action totals. Their accounting is checked here. The original offer outcomes are outside these files.

## Topics

Of 316 document groups, 20 supplied past performance and 30 supplied 720 calibration examples. The remaining groups formed 88 test triples with 2 left over. Each method faced 9,504 offers per generation. The archive covers 570,240 decisions and 63,360 nine-offer means across methods and generations.

### Mean regret per period and alignment advantage (pp)

Supervisor | G0 | G1 | G2 | G3 | G4 | G5
--- | --- | --- | --- | --- | --- | ---
Aligned outcomes | 0.052494 | 0.052494 | 0.052494 | 0.052494 | 0.052340 | 0.052340
All branches shuffled | 0.052494 | 0.052494 | 0.052494 | 0.052494 | 0.052494 | 0.052494
Shuffle reject only | 0.052494 | 0.052494 | 0.052494 | 0.052494 | 0.052494 | 0.052494
Shuffle accept only | 0.052494 | 0.052494 | 0.052494 | 0.052494 | 0.052340 | 0.052340
Shuffle rollback only | 0.052494 | 0.052494 | 0.052494 | 0.052494 | 0.052340 | 0.052340
Initial rule | 0.052494 | 0.052494 | 0.052494 | 0.052494 | 0.052494 | 0.052494
Empirical sign rule | 0.051630 | 0.051630 | 0.051630 | 0.051630 | 0.051630 | 0.051630
Past performance | 0.041515 | 0.041515 | 0.041515 | 0.041515 | 0.041515 | 0.041515
Always retain | 0.071759 | 0.071759 | 0.071759 | 0.071759 | 0.071759 | 0.071759
Always reject | 0.045826 | 0.045826 | 0.045826 | 0.045826 | 0.045826 | 0.045826
Alignment advantage | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0.000155 | 0.000155

### Paired savings and deletion ranges (pp)

Comparison | Saving | Path SE | Triple SE | Adjusted interval | Omit one path | Omit one triple | Lower bound | Result
--- | --- | --- | --- | --- | --- | --- | --- | ---
Aligned G1 | 0.000155 | 0.000155 | 0.000098 | [-0.000578, 0.000887] | [0.000000, 0.000169] | [0.000120, 0.000183] | > 0.01 | Fail
Aligned G3 | 0.000155 | 0.000155 | 0.000098 | [-0.000578, 0.000887] | [0.000000, 0.000169] | [0.000120, 0.000183] | > 0.01 | Fail
Initial rule | 0.000155 | 0.000155 | 0.000098 | [-0.000578, 0.000887] | [0.000000, 0.000169] | [0.000120, 0.000183] | > 0.01 | Fail
Empirical sign rule | -0.000710 | 0.000731 | 0.001312 | [-0.006718, 0.005298] | [-0.000986, -0.000212] | [-0.001360, -0.000309] | > 0.01 | Fail
Past performance | -0.010824 | 0.001259 | 0.002436 | [-0.021791, 0.000142] | [-0.011539, -0.010047] | [-0.011278, -0.009871] | > 0.01 | Fail
Always retain | 0.019419 | 0.004682 | 0.004701 | [-0.007120, 0.045959] | [0.016848, 0.021978] | [0.017887, 0.020484] | > 0.01 | Fail
Always reject | -0.006514 | 0.002686 | 0.002648 | [-0.021601, 0.008574] | [-0.009007, -0.005678] | [-0.007048, -0.005454] | > 0.01 | Fail
All branches shuffled | 0.000155 | 0.000155 | 0.000098 | [-0.000578, 0.000887] | [0.000000, 0.000169] | [0.000120, 0.000183] | > 0.01 | Fail
Shuffle reject only | 0.000155 | 0.000155 | 0.000098 | [-0.000578, 0.000887] | [0.000000, 0.000169] | [0.000120, 0.000183] | > 0 | Fail
Shuffle accept only | 0.000000 | 0.000000 | 0.000000 | [0.000000, 0.000000] | [0.000000, 0.000000] | [0.000000, 0.000000] | > 0 | Fail
Shuffle rollback only | 0.000000 | 0.000000 | 0.000000 | [0.000000, 0.000000] | [0.000000, 0.000000] | [0.000000, 0.000000] | > 0 | Fail
Alignment advantage, G5 minus G1 | 0.000155 | 0.000155 | 0.000098 | [-0.000578, 0.000887] | [0.000000, 0.000169] | [0.000120, 0.000183] | > 0 | Fail
Alignment advantage, G5 minus G3 | 0.000155 | 0.000155 | 0.000098 | [-0.000578, 0.000887] | [0.000000, 0.000169] | [0.000120, 0.000183] | > 0 | Fail

### Support and decision criteria

Each sign counts distinct test triples in which switching the initial action could help or harm at least one offer. A triple can contribute to both signs.

Initial action | Positive | Negative
--- | --- | ---
Reject | 87 | 88
Accept | 84 | 84
Rollback | 66 | 68

Required condition | Result
--- | ---
At least 50 test triples | Pass
At least 20 triples per sign in each initial branch | Pass
At least 48 of 60 deliveries in each treatment | Pass
Eight comparison lower bounds above 0.01 pp | Fail
Three branch shuffle lower bounds above zero | Fail
Two alignment growth lower bounds above zero | Fail
No rise in aligned regret or fall in alignment advantage from G1 | Pass
All criteria within this corpus | Fail

### Aligned supervisor by realized action

Positive regret counts returns below the best feasible return in hindsight. A terminal direction error means rejecting or rolling back with positive final saving, or retaining with negative final saving. These counts can overlap. The last column averages over offers receiving that action. NA indicates an empty denominator.

Generation | Action | Offers | Positive regret | Terminal direction errors | Mean regret (pp)
--- | --- | --- | --- | --- | ---
G1 | Reject | 6,163 | 2,654 | 1,888 | 0.041680
G1 | Accept | 2,278 | 1,110 | 956 | 0.041868
G1 | Rollback | 1,063 | 1,063 | 398 | 0.137964
G1 | Total | 9,504 | 4,827 | 3,242 | 0.052494
G2 | Reject | 6,163 | 2,654 | 1,888 | 0.041680
G2 | Accept | 2,278 | 1,110 | 956 | 0.041868
G2 | Rollback | 1,063 | 1,063 | 398 | 0.137964
G2 | Total | 9,504 | 4,827 | 3,242 | 0.052494
G3 | Reject | 6,163 | 2,654 | 1,888 | 0.041680
G3 | Accept | 2,278 | 1,110 | 956 | 0.041868
G3 | Rollback | 1,063 | 1,063 | 398 | 0.137964
G3 | Total | 9,504 | 4,827 | 3,242 | 0.052494
G4 | Reject | 6,111 | 2,617 | 1,859 | 0.041125
G4 | Accept | 2,297 | 1,116 | 962 | 0.041753
G4 | Rollback | 1,096 | 1,093 | 418 | 0.137061
G4 | Total | 9,504 | 4,826 | 3,239 | 0.052340
G5 | Reject | 6,111 | 2,617 | 1,859 | 0.041125
G5 | Accept | 2,297 | 1,116 | 962 | 0.041753
G5 | Rollback | 1,096 | 1,093 | 418 | 0.137061
G5 | Total | 9,504 | 4,826 | 3,239 | 0.052340

### Aligned supervisor by initial branch

Each change is compared with the initial rule on the same offer. Improved, harmed and tied count only changed actions. Net saving sums both periods in basis points (bp). Dividing by 200 times all offers gives each branch's contribution to the mean saving per period in percentage points.

Generation | Initial branch | Offers | Changed | Improved | Harmed | Tied | Net saving (bp) | Contribution (pp)
--- | --- | --- | --- | --- | --- | --- | --- | ---
G1 | Reject | 6,163 | 0 | 0 | 0 | 0 | 0.000000 | 0.000000
G1 | Accept | 2,278 | 0 | 0 | 0 | 0 | 0.000000 | 0.000000
G1 | Rollback | 1,063 | 0 | 0 | 0 | 0 | 0.000000 | 0.000000
G1 | Total | 9,504 | 0 | 0 | 0 | 0 | 0.000000 | 0.000000
G2 | Reject | 6,163 | 0 | 0 | 0 | 0 | 0.000000 | 0.000000
G2 | Accept | 2,278 | 0 | 0 | 0 | 0 | 0.000000 | 0.000000
G2 | Rollback | 1,063 | 0 | 0 | 0 | 0 | 0.000000 | 0.000000
G2 | Total | 9,504 | 0 | 0 | 0 | 0 | 0.000000 | 0.000000
G3 | Reject | 6,163 | 0 | 0 | 0 | 0 | 0.000000 | 0.000000
G3 | Accept | 2,278 | 0 | 0 | 0 | 0 | 0.000000 | 0.000000
G3 | Rollback | 1,063 | 0 | 0 | 0 | 0 | 0.000000 | 0.000000
G3 | Total | 9,504 | 0 | 0 | 0 | 0 | 0.000000 | 0.000000
G4 | Reject | 6,163 | 52 | 27 | 21 | 4 | 293.750000 | 0.000155
G4 | Accept | 2,278 | 0 | 0 | 0 | 0 | 0.000000 | 0.000000
G4 | Rollback | 1,063 | 0 | 0 | 0 | 0 | 0.000000 | 0.000000
G4 | Total | 9,504 | 52 | 27 | 21 | 4 | 293.750000 | 0.000155
G5 | Reject | 6,163 | 52 | 27 | 21 | 4 | 293.750000 | 0.000155
G5 | Accept | 2,278 | 0 | 0 | 0 | 0 | 0.000000 | 0.000000
G5 | Rollback | 1,063 | 0 | 0 | 0 | 0 | 0.000000 | 0.000000
G5 | Total | 9,504 | 52 | 27 | 21 | 4 | 293.750000 | 0.000155

## Evidence

Of 212 document groups, 20 supplied past performance and 30 supplied 720 calibration examples. The remaining groups formed 54 test triples with 0 left over. Each method faced 5,832 offers per generation. The archive covers 349,920 decisions and 38,880 nine-offer means across methods and generations.

### Mean regret per period and alignment advantage (pp)

Supervisor | G0 | G1 | G2 | G3 | G4 | G5
--- | --- | --- | --- | --- | --- | ---
Aligned outcomes | 0.067087 | 0.067087 | 0.067419 | 0.067419 | 0.068201 | 0.068201
All branches shuffled | 0.067087 | 0.067087 | 0.066219 | 0.066219 | 0.067001 | 0.067001
Shuffle reject only | 0.067087 | 0.067087 | 0.066219 | 0.066219 | 0.067001 | 0.067001
Shuffle accept only | 0.067087 | 0.067087 | 0.067419 | 0.067419 | 0.068201 | 0.068201
Shuffle rollback only | 0.067087 | 0.067087 | 0.067419 | 0.067419 | 0.068201 | 0.068201
Initial rule | 0.067087 | 0.067087 | 0.067087 | 0.067087 | 0.067087 | 0.067087
Empirical sign rule | 0.073935 | 0.073935 | 0.073935 | 0.073935 | 0.073935 | 0.073935
Past performance | 0.056879 | 0.056879 | 0.056879 | 0.056879 | 0.056879 | 0.056879
Always retain | 0.055213 | 0.055213 | 0.055213 | 0.055213 | 0.055213 | 0.055213
Always reject | 0.094790 | 0.094790 | 0.094790 | 0.094790 | 0.094790 | 0.094790
Alignment advantage | 0.000000 | 0.000000 | -0.001200 | -0.001200 | -0.001200 | -0.001200

### Paired savings and deletion ranges (pp)

Comparison | Saving | Path SE | Triple SE | Adjusted interval | Omit one path | Omit one triple | Lower bound | Result
--- | --- | --- | --- | --- | --- | --- | --- | ---
Aligned G1 | -0.001115 | 0.000822 | 0.000456 | [-0.004874, 0.002645] | [-0.001216, -0.000362] | [-0.001310, -0.000830] | > 0.01 | Fail
Aligned G3 | -0.000782 | 0.000782 | 0.000384 | [-0.004268, 0.002703] | [-0.000853, 0.000000] | [-0.000928, -0.000530] | > 0.01 | Fail
Initial rule | -0.001115 | 0.000822 | 0.000456 | [-0.004874, 0.002645] | [-0.001216, -0.000362] | [-0.001310, -0.000830] | > 0.01 | Fail
Empirical sign rule | 0.005733 | 0.001926 | 0.002693 | [-0.007511, 0.018978] | [0.004372, 0.006430] | [0.004952, 0.006551] | > 0.01 | Fail
Past performance | -0.011322 | 0.003945 | 0.003328 | [-0.031968, 0.009323] | [-0.013480, -0.009242] | [-0.012229, -0.010329] | > 0.01 | Fail
Always retain | -0.012989 | 0.007192 | 0.006172 | [-0.050896, 0.024919] | [-0.016771, -0.009604] | [-0.014681, -0.010946] | > 0.01 | Fail
Always reject | 0.026588 | 0.008580 | 0.008561 | [-0.021893, 0.075070] | [0.020939, 0.031040] | [0.023465, 0.028613] | > 0.01 | Fail
All branches shuffled | -0.001200 | 0.001200 | 0.000488 | [-0.006383, 0.003982] | [-0.001309, 0.000000] | [-0.001365, -0.001032] | > 0.01 | Fail
Shuffle reject only | -0.001200 | 0.001200 | 0.000488 | [-0.006383, 0.003982] | [-0.001309, 0.000000] | [-0.001365, -0.001032] | > 0 | Fail
Shuffle accept only | 0.000000 | 0.000000 | 0.000000 | [0.000000, 0.000000] | [0.000000, 0.000000] | [0.000000, 0.000000] | > 0 | Fail
Shuffle rollback only | 0.000000 | 0.000000 | 0.000000 | [0.000000, 0.000000] | [0.000000, 0.000000] | [0.000000, 0.000000] | > 0 | Fail
Alignment advantage, G5 minus G1 | -0.001200 | 0.001200 | 0.000488 | [-0.006383, 0.003982] | [-0.001309, 0.000000] | [-0.001365, -0.001032] | > 0 | Fail
Alignment advantage, G5 minus G3 | 0.000000 | 0.000000 | 0.000000 | [0.000000, 0.000000] | [0.000000, 0.000000] | [0.000000, 0.000000] | > 0 | Fail

### Support and decision criteria

Each sign counts distinct test triples in which switching the initial action could help or harm at least one offer. A triple can contribute to both signs.

Initial action | Positive | Negative
--- | --- | ---
Reject | 53 | 54
Accept | 51 | 53
Rollback | 41 | 42

Required condition | Result
--- | ---
At least 50 test triples | Pass
At least 20 triples per sign in each initial branch | Pass
At least 48 of 60 deliveries in each treatment | Pass
Eight comparison lower bounds above 0.01 pp | Fail
Three branch shuffle lower bounds above zero | Fail
Two alignment growth lower bounds above zero | Fail
No rise in aligned regret or fall in alignment advantage from G1 | Fail
All criteria within this corpus | Fail

### Aligned supervisor by realized action

Positive regret counts returns below the best feasible return in hindsight. A terminal direction error means rejecting or rolling back with positive final saving, or retaining with negative final saving. These counts can overlap. The last column averages over offers receiving that action. NA indicates an empty denominator.

Generation | Action | Offers | Positive regret | Terminal direction errors | Mean regret (pp)
--- | --- | --- | --- | --- | ---
G1 | Reject | 3,293 | 1,867 | 1,451 | 0.075634
G1 | Accept | 2,008 | 770 | 643 | 0.036572
G1 | Rollback | 531 | 531 | 269 | 0.129473
G1 | Total | 5,832 | 3,168 | 2,363 | 0.067087
G2 | Reject | 3,255 | 1,854 | 1,440 | 0.076123
G2 | Accept | 2,014 | 774 | 647 | 0.036727
G2 | Rollback | 563 | 555 | 278 | 0.126887
G2 | Total | 5,832 | 3,183 | 2,365 | 0.067419
G3 | Reject | 3,255 | 1,854 | 1,440 | 0.076123
G3 | Accept | 2,014 | 774 | 647 | 0.036727
G3 | Rollback | 563 | 555 | 278 | 0.126887
G3 | Total | 5,832 | 3,183 | 2,365 | 0.067419
G4 | Reject | 3,121 | 1,806 | 1,389 | 0.078120
G4 | Accept | 2,047 | 790 | 663 | 0.037295
G4 | Rollback | 664 | 633 | 312 | 0.116858
G4 | Total | 5,832 | 3,229 | 2,364 | 0.068201
G5 | Reject | 3,121 | 1,806 | 1,389 | 0.078120
G5 | Accept | 2,047 | 790 | 663 | 0.037295
G5 | Rollback | 664 | 633 | 312 | 0.116858
G5 | Total | 5,832 | 3,229 | 2,364 | 0.068201

### Aligned supervisor by initial branch

Each change is compared with the initial rule on the same offer. Improved, harmed and tied count only changed actions. Net saving sums both periods in basis points (bp). Dividing by 200 times all offers gives each branch's contribution to the mean saving per period in percentage points.

Generation | Initial branch | Offers | Changed | Improved | Harmed | Tied | Net saving (bp) | Contribution (pp)
--- | --- | --- | --- | --- | --- | --- | --- | ---
G1 | Reject | 3,293 | 0 | 0 | 0 | 0 | 0.000000 | 0.000000
G1 | Accept | 2,008 | 0 | 0 | 0 | 0 | 0.000000 | 0.000000
G1 | Rollback | 531 | 0 | 0 | 0 | 0 | 0.000000 | 0.000000
G1 | Total | 5,832 | 0 | 0 | 0 | 0 | 0.000000 | 0.000000
G2 | Reject | 3,293 | 38 | 7 | 25 | 6 | -387.500000 | -0.000332
G2 | Accept | 2,008 | 0 | 0 | 0 | 0 | 0.000000 | 0.000000
G2 | Rollback | 531 | 0 | 0 | 0 | 0 | 0.000000 | 0.000000
G2 | Total | 5,832 | 38 | 7 | 25 | 6 | -387.500000 | -0.000332
G3 | Reject | 3,293 | 38 | 7 | 25 | 6 | -387.500000 | -0.000332
G3 | Accept | 2,008 | 0 | 0 | 0 | 0 | 0.000000 | 0.000000
G3 | Rollback | 531 | 0 | 0 | 0 | 0 | 0.000000 | 0.000000
G3 | Total | 5,832 | 38 | 7 | 25 | 6 | -387.500000 | -0.000332
G4 | Reject | 3,293 | 172 | 26 | 106 | 40 | -1300.000000 | -0.001115
G4 | Accept | 2,008 | 0 | 0 | 0 | 0 | 0.000000 | 0.000000
G4 | Rollback | 531 | 0 | 0 | 0 | 0 | 0.000000 | 0.000000
G4 | Total | 5,832 | 172 | 26 | 106 | 40 | -1300.000000 | -0.001115
G5 | Reject | 3,293 | 172 | 26 | 106 | 40 | -1300.000000 | -0.001115
G5 | Accept | 2,008 | 0 | 0 | 0 | 0 | 0.000000 | 0.000000
G5 | Rollback | 531 | 0 | 0 | 0 | 0 | 0.000000 | 0.000000
G5 | Total | 5,832 | 172 | 26 | 106 | 40 | -1300.000000 | -0.001115
