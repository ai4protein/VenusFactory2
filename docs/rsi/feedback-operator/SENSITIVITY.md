# Sensitivity checks and audit of the update process

The primary [analysis plan](PROTOCOL.md) is unchanged. These checks were specified during model collection before the external inventory was scored.

## Dependence on the permutation

The primary comparison uses one reassignment of observed outcomes per action and path. This preserves the distribution of potential benefits within each action, but the losses after adaptation can change. Repeat the reassignment 31 more times using ascending SHA-256 of ASCII `vf-operator-repeat-v1|r|path|action|index`, with r from 1 to 31 and a zero-based index within each original action. Keep each draw fixed from G0 to G5. Use the original sealed programs and matched contexts. For each draw average the difference between permuted and aligned losses equally across paths and groups. Report the median, range and number of positive, negative and tied differences, including changes from G1 and G3. The main draw is numbered zero. Report the additional draws separately as well. The draws are sensitivity checks on the same publications.

## Decision opportunities

For every round, compare the recorded incumbent and proposed learner on fresh blocks. Report the number of accepted, rejected, withdrawn and missing proposals. Use the sign of the C saving to identify rejected improvements, continued harms and positive alternatives that were withdrawn. For each such error report the value of the chosen action and the best feasible action in hindsight, with total values 0, B or B+C. C by itself does not reflect the price paid in B. Track the next response and whether an altered table was installed. Record whether it had a subsequent round with a delivered offer. A later change can coincide with a past error without demonstrating a causal effect of that error.

In the external assessment the three corrections only affect their own original branch. Count the corrections and harms on that common denominator. For each path check whether the ordinary G5 learner actually differs in parameters and mean performance from G1 and G3. Record single-path deletion ranges and the number of paths with nonzero contrasts. If an apparently strong change depends on few paths or few document groups, report this limitation.
