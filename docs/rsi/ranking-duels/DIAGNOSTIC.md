# Post hoc memory audit

The [screen](PROTOCOL.md) failed after the implementation lock
0b6ecc7. Both tasks produced exactly zero strict probe successes after
A and R. In blocks, rotating earlier results gave three more total hits
and two more terminal hits than keeping them aligned. The following
descriptive checks use the same data. They cannot reverse any decision.

1. Use the complete training judgments only for an audit. Without changing
   the original trajectory, count strict errors before the last decision
   and strict successes for the comparator selected on that trajectory,
   even if not probed. Count streams separately. A second diagnostic
   allows *any* eligible comparison in the same menu, both by action and
   without preserving the vote. Hold is compared with each eligible move,
   and each switch with hold. A pool can offer both signs for a refusal.
   These are upper bounds for coverage on fixed menus. The menus might
   change if the policy were allowed to see these extra labels.
2. Evaluate every subset of the G4 probe records on the same equal-start
   challenge, preserving order. Do not alter the stored contexts, features
   or stack history of other training decisions. For each record, average
   its marginal effect over all insertion orders: a preceding subset of
   size k among n-1 others has weight 1 / (n * binomial(n-1,k)). Report
   exact rational sums by observed error, strict success and tie, and by
   action. Check that all contributions add to G4 minus G0. This allocates
   effects of using the stored records. It does not estimate effects of
   forcing different actions during data collection.
3. Enumerate distinct permutations of the observed signed move outcomes
   in each frozen training history. Keep prior cues and menu contrasts
   fixed. Recompute the signals and the challenge with the reassigned
   outcomes. Convolve the eight per-stream histograms to describe the
   fraction of joint assignments that equal or exceed aligned yield.
   No independence or exchangeability model is asserted for the adaptive
   training observations. These fractions are not p-values.
4. Resolve the gain from paid reads into application changes and changes
   from substituting a probe for application, on the actual paths of G0
   and G4. Split paid gains on complete pairs from any remaining tail.
   For each task show the largest one-record effect by absolute terminal
   contribution, resolving ties by stream then record. Retain all records,
   including those with no effect, and all reported endpoint failures.
