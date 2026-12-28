# Interpretation and sensitivity checks before follow-up scoring

These additions follow an independent review while the requests were running.
They do not replace any prespecified comparison or affect delivery or scoring
thresholds. The first four articles of every held episode have **known**
labels at screening. The judgment hidden at choice time is for the remaining
eight. This clarifies the opening scope of [the design](DESIGN.md).

The recorded e and f inputs encode mistakes of the lowest-loss screening
choice. They do not directly encode the writer's own previous errors.
The writer sees its parent actions on released episodes. A fixed memory
contains three possible sets of historical features, one per screening
winner. Compile them without retaining historical rows, then verify that
every warm prediction of every generation can be reproduced. Shuffling
audits inside a wave and the same winner stratum preserves every sum. This
invariance follows from the formulas. A contrast against arbitrary shuffles
can identify sensitivity to winner strata, at most. It cannot distinguish
individual pairings within those strata.

The six-field ablations in [the analysis plan](SPEC.md) leave an indirect
path. When adoption wins the screen, the cost of a missed reversion uses
the audit loss of adoption as its comparator. The analogous path exists
for reversion. In a second diagnostic replace the suppressed action's audit
loss with the hold loss throughout the bank before removing its six fields.
Keep all screens, original winners and counts fixed. Check invariance to
changing the suppressed audit column. Compare the full program and the
original six-field mask to this removal on exactly the same queues, retaining
all three choices. This isolates a path through memory at decision time.
It cannot remove information encountered while writing the program.
